package com.panelcompu.app;

import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.speech.RecognizerIntent;
import java.util.ArrayList;
import org.json.JSONObject;
import android.content.SharedPreferences;
import android.graphics.Color;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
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

    void loadPanel() {
        if (panelUrl().length() == 0) {
            showSetup("Escribí la dirección que muestra la compu (abrí 127.0.0.1:8770/info en la compu)");
            return;
        }
        web.loadUrl(panelUrl());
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
    }

    @Override
    protected void onPause() {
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
            return 3;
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
