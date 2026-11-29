package com.panelcompu.app;

import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.speech.RecognizerIntent;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.ArrayList;
import org.json.JSONObject;
import android.content.SharedPreferences;
import android.graphics.Color;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.os.VibrationEffect;
import android.os.Vibrator;
import android.view.View;
import android.view.Window;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.view.WindowManager;
import android.webkit.JavascriptInterface;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

/** Panel de la compu: abre el panel a pantalla completa, sin barra de direcciones. */
public class MainActivity extends Activity {
    static final String DEFAULT_URL = "";  // la primera vez se pide la direccion de la compu

    static final int REQ_VOICE = 42;
    WebView web;
    String voiceTarget = "";
    SharedPreferences prefs;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        prefs = getSharedPreferences("panel", MODE_PRIVATE);

        Window w = getWindow();
        w.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);  // la pantalla no se apaga
        w.setStatusBarColor(Color.BLACK);
        w.setNavigationBarColor(Color.BLACK);

        web = new WebView(this);
        web.setBackgroundColor(Color.BLACK);
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setCacheMode(WebSettings.LOAD_NO_CACHE);
        s.setMediaPlaybackRequiresUserGesture(false);
        web.addJavascriptInterface(new Bridge(), "App");
        web.setWebViewClient(new WebViewClient() {
            @Override
            public void onReceivedError(WebView view, WebResourceRequest req, WebResourceError err) {
                if (req.isForMainFrame()) showSetup("No pude conectar con la compu");
            }

            @SuppressWarnings("deprecation")
            @Override
            public void onReceivedError(WebView view, int code, String desc, String url) {
                if (Build.VERSION.SDK_INT < 23) showSetup("No pude conectar con la compu");
            }
        });

        setContentView(web);
        hideBars();
        loadPanel();
    }

    String panelUrl() {
        return prefs.getString("url", DEFAULT_URL);
    }

    volatile boolean probing = false;
    volatile String loadedBase = "";
    final Handler handler = new Handler(Looper.getMainLooper());

    /** Si estamos por Tailscale, cada 20 s se fija si volviste a casa y se pasa al Wi-Fi (anda mas rapido). */
    final Runnable homeCheck = new Runnable() {
        public void run() {
            checkHome();
            handler.postDelayed(this, 20000);
        }
    };

    boolean onTailscale() {
        String b = prefs.getString("url2", "");
        return b.length() > 0 && loadedBase.equals(b);
    }

    void checkHome() {
        if (!onTailscale() || probing) return;
        final String home = panelUrl();
        if (home.length() == 0) return;
        new Thread(new Runnable() {
            public void run() {
                if (answers(home, 1200)) {
                    runOnUiThread(new Runnable() {
                        public void run() {
                            if (onTailscale()) loadPanel();   // loadPanel prueba primero la de casa
                        }
                    });
                }
            }
        }).start();
    }

    /** Prueba las direcciones guardadas (la de casa y la de Tailscale) y abre la primera que conteste. */
    void loadPanel() {
        final String a = panelUrl(), b = prefs.getString("url2", "");
        if (a.length() == 0 && b.length() == 0) {
            showSetup("Escribí la dirección que muestra la compu (abrí 127.0.0.1:8770/info en la compu)");
            return;
        }
        if (probing) return;
        probing = true;
        new Thread(new Runnable() {
            public void run() {
                String ok = null;
                for (int round = 0; round < 2 && ok == null; round++) {
                    for (String u : new String[]{a, b}) {
                        if (u.length() > 0 && answers(u, round == 0 ? 1500 : 4000)) { ok = u; break; }
                    }
                }
                final String found = ok;
                probing = false;
                runOnUiThread(new Runnable() {
                    public void run() {
                        if (found == null) {
                            showSetup("No encuentro la compu. Fijate que esté prendida y conectada (o Tailscale activo si estás afuera).");
                            return;
                        }
                        loadedBase = found;
                        String pin = prefs.getString("pin", "");
                        web.loadUrl(found + (pin.length() > 0 ? "?k=" + Uri.encode(pin) : ""));
                    }
                });
            }
        }).start();
    }

    /** true si en esa direccion responde el servidor del Panel. */
    static boolean answers(String base, int timeout) {
        HttpURLConnection c = null;
        try {
            c = (HttpURLConnection) new URL(base + "api/check").openConnection();
            c.setConnectTimeout(timeout);
            c.setReadTimeout(timeout);
            int code = c.getResponseCode();
            String server = c.getHeaderField("Server");
            return (code == 200 || code == 401) && server != null && server.contains("PanelCompu");
        } catch (Exception e) {
            return false;
        } finally {
            if (c != null) c.disconnect();
        }
    }

    void showSetup(String msg) {
        web.loadUrl("file:///android_asset/setup.html?e=" + Uri.encode(msg == null ? "" : msg));
    }

    @SuppressWarnings("deprecation")
    void hideBars() {
        if (Build.VERSION.SDK_INT >= 30) {
            WindowInsetsController c = getWindow().getInsetsController();
            if (c != null) {
                c.hide(WindowInsets.Type.statusBars() | WindowInsets.Type.navigationBars());
                c.setSystemBarsBehavior(WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE);
            }
        } else {
            getWindow().getDecorView().setSystemUiVisibility(
                    View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY
                            | View.SYSTEM_UI_FLAG_FULLSCREEN
                            | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION
                            | View.SYSTEM_UI_FLAG_LAYOUT_STABLE
                            | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION
                            | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN);
        }
    }

    @Override
    public void onWindowFocusChanged(boolean hasFocus) {
        super.onWindowFocusChanged(hasFocus);
        if (hasFocus) hideBars();
    }

    @Override
    protected void onResume() {
        super.onResume();
        web.onResume();
        hideBars();
        handler.removeCallbacks(homeCheck);
        handler.postDelayed(homeCheck, 1500);
    }

    @Override
    protected void onPause() {
        handler.removeCallbacks(homeCheck);
        web.onPause();
        super.onPause();
    }

    @SuppressWarnings("deprecation")
    @Override
    public void onBackPressed() {
        String u = web.getUrl();
        if (u != null && u.startsWith("file:")) {
            loadPanel();
            return;
        }
        super.onBackPressed();
    }

    @Override
    protected void onActivityResult(int req, int res, Intent data) {
        super.onActivityResult(req, res, data);
        if (req != REQ_VOICE) return;
        String text = null;
        if (res == RESULT_OK && data != null) {
            ArrayList<String> r = data.getStringArrayListExtra(RecognizerIntent.EXTRA_RESULTS);
            if (r != null && !r.isEmpty()) text = r.get(0);
        }
        sendVoice(text, text == null ? "cancel" : "");
    }

    void sendVoice(String text, String err) {
        String js = "window.onVoice && window.onVoice(" + JSONObject.quote(text == null ? "" : text) + ","
                + JSONObject.quote(voiceTarget) + "," + JSONObject.quote(err) + ")";
        web.evaluateJavascript(js, null);
    }

    /** Funciones que el panel puede usar desde JavaScript (window.App). */
    class Bridge {
        @JavascriptInterface
        public String getUrl() {
            return panelUrl();
        }

        @JavascriptInterface
        public void save(String input) {
            String x = input == null ? "" : input.trim();
            if (x.length() == 0) return;
            if (!x.startsWith("http://") && !x.startsWith("https://")) x = "http://" + x;
            while (x.endsWith("/")) x = x.substring(0, x.length() - 1);
            if (!x.matches("^https?://[^/]+:\\d+.*$")) x = x + ":8770";
            x = x + "/";
            prefs.edit().putString("url", x).apply();
            retry();
        }

        @JavascriptInterface
        public void retry() {
            runOnUiThread(new Runnable() {
                public void run() {
                    loadPanel();
                }
            });
        }

        /** Dictado por voz: abre el reconocedor de voz del celu y devuelve el texto a window.onVoice */
        @JavascriptInterface
        public void listen(final String target) {
            runOnUiThread(new Runnable() {
                public void run() {
                    voiceTarget = target == null ? "" : target;
                    Intent i = new Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH);
                    i.putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM);
                    i.putExtra(RecognizerIntent.EXTRA_LANGUAGE, "es-AR");
                    i.putExtra(RecognizerIntent.EXTRA_PROMPT, "Hablá ahora");
                    try {
                        startActivityForResult(i, REQ_VOICE);
                    } catch (ActivityNotFoundException e) {
                        sendVoice(null, "no-app");
                    }
                }
            });
        }

        @JavascriptInterface
        public int version() {
            return 6;
        }

        /** El panel avisa sus direcciones: la de la red de casa y la de Tailscale (para usarlo desde afuera). */
        @JavascriptInterface
        public void setAddrs(String lan, String tailscale, int port) {
            SharedPreferences.Editor e = prefs.edit();
            if (lan != null && lan.length() > 0 && !lan.startsWith("127.")) e.putString("url", "http://" + lan + ":" + port + "/");
            if (tailscale != null && tailscale.length() > 0) e.putString("url2", "http://" + tailscale + ":" + port + "/");
            e.apply();
        }

        /** Se guarda el PIN para no pedirlo de nuevo al entrar por otra direccion. */
        @JavascriptInterface
        public void savePin(String pin) {
            if (pin != null && pin.matches("^[0-9]{4,8}$")) prefs.edit().putString("pin", pin).apply();
        }

        /** "casa" o "tailscale": por donde esta conectado ahora (para mostrarlo en el panel). */
        @JavascriptInterface
        public String where() {
            String b = prefs.getString("url2", "");
            return onTailscale() ? "tailscale" : "casa";
        }

        @JavascriptInterface
        public void setup() {
            runOnUiThread(new Runnable() {
                public void run() {
                    showSetup("");
                }
            });
        }

        @JavascriptInterface
        @SuppressWarnings("deprecation")
        public void vibrate(int ms) {
            Vibrator v = (Vibrator) getSystemService(VIBRATOR_SERVICE);
            if (v == null) return;
            if (Build.VERSION.SDK_INT >= 26) {
                v.vibrate(VibrationEffect.createOneShot(ms, VibrationEffect.DEFAULT_AMPLITUDE));
            } else {
                v.vibrate(ms);
            }
        }
    }
}
