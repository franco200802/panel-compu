package com.panelcompu.app;

import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.graphics.Bitmap;
import android.speech.RecognizerIntent;
import java.io.ByteArrayInputStream;
import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.net.HttpURLConnection;
import java.net.InetAddress;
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
import android.view.InputDevice;
import android.view.KeyEvent;
import android.view.MotionEvent;
import android.view.View;
import android.view.Window;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.view.WindowManager;
import android.webkit.JavascriptInterface;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

/** Panel de la compu: abre el panel a pantalla completa, sin barra de direcciones. */
public class MainActivity extends Activity {
    static final String DEFAULT_URL = "";  // la primera vez se pide la direccion de la compu
    static final String SETUP_URL = "file:///android_asset/setup.html";

    static final int REQ_VOICE = 42;

    // ------------------------------------------------------------------ control (joystick)
    // El control conectado al celu (por Bluetooth) se manda a la compu, que lo muestra como un control de Xbox.
    static final int PAD_PORT = 8771;
    volatile int padButtons = 0, hatBits = 0, padSeq = 0;
    volatile boolean l2 = false, r2 = false, padDirty = false;
    volatile float lx, ly, rx, ry, lt, rt;
    volatile long padLast = 0;
    volatile String padName = "";
    volatile boolean appVisible = false;

    /** true si hay un control (joystick) conectado al celu ahora mismo. */
    static boolean padConnected() {
        for (int id : InputDevice.getDeviceIds()) {
            InputDevice d = InputDevice.getDevice(id);
            if (d != null && !d.isVirtual() && (d.getSources() & InputDevice.SOURCE_GAMEPAD) == InputDevice.SOURCE_GAMEPAD) return true;
        }
        return false;
    }

    void padStart() {
        if (padThread == null || !padThread.isAlive()) {
            padThread = new Thread(new Runnable() { public void run() { padLoop(); } });
            padThread.start();
        }
    }
    Thread padThread;

    static boolean isPad(int source) {
        return (source & InputDevice.SOURCE_GAMEPAD) == InputDevice.SOURCE_GAMEPAD
                || (source & InputDevice.SOURCE_JOYSTICK) == InputDevice.SOURCE_JOYSTICK;
    }

    /** Boton de Android -> boton de Xbox (los valores del driver XUSB). */
    static int xusb(int key) {
        switch (key) {
            case KeyEvent.KEYCODE_BUTTON_A: return 0x1000;      // X (cruz)
            case KeyEvent.KEYCODE_BUTTON_B: return 0x2000;      // circulo
            case KeyEvent.KEYCODE_BUTTON_X: return 0x4000;      // cuadrado
            case KeyEvent.KEYCODE_BUTTON_Y: return 0x8000;      // triangulo
            case KeyEvent.KEYCODE_BUTTON_L1: return 0x0100;
            case KeyEvent.KEYCODE_BUTTON_R1: return 0x0200;
            case KeyEvent.KEYCODE_BUTTON_THUMBL: return 0x0040;
            case KeyEvent.KEYCODE_BUTTON_THUMBR: return 0x0080;
            case KeyEvent.KEYCODE_BUTTON_START: return 0x0010; // options
            case KeyEvent.KEYCODE_BUTTON_SELECT: return 0x0020; // share
            case KeyEvent.KEYCODE_BUTTON_MODE: return 0x0400;   // PS
            case KeyEvent.KEYCODE_DPAD_UP: return 0x0001;
            case KeyEvent.KEYCODE_DPAD_DOWN: return 0x0002;
            case KeyEvent.KEYCODE_DPAD_LEFT: return 0x0004;
            case KeyEvent.KEYCODE_DPAD_RIGHT: return 0x0008;
        }
        return 0;
    }

    @Override
    public boolean dispatchKeyEvent(KeyEvent e) {
        if (isPad(e.getSource()) || e.getKeyCode() == KeyEvent.KEYCODE_BUTTON_L2 || e.getKeyCode() == KeyEvent.KEYCODE_BUTTON_R2) {
            int k = e.getKeyCode(), m = xusb(k);
            boolean down = e.getAction() == KeyEvent.ACTION_DOWN, up = e.getAction() == KeyEvent.ACTION_UP;
            if (k == KeyEvent.KEYCODE_BUTTON_L2) { if (down) l2 = true; if (up) l2 = false; }
            else if (k == KeyEvent.KEYCODE_BUTTON_R2) { if (down) r2 = true; if (up) r2 = false; }
            else if (m == 0) return super.dispatchKeyEvent(e);
            if (down) padButtons |= m;
            if (up) padButtons &= ~m;
            padTouched(e.getDevice());
            return true;   // el panel no recibe los botones del control
        }
        return super.dispatchKeyEvent(e);
    }

    @Override
    public boolean dispatchGenericMotionEvent(MotionEvent e) {
        if (isPad(e.getSource()) && e.getAction() == MotionEvent.ACTION_MOVE) {
            lx = e.getAxisValue(MotionEvent.AXIS_X);
            ly = -e.getAxisValue(MotionEvent.AXIS_Y);
            rx = e.getAxisValue(MotionEvent.AXIS_Z);
            ry = -e.getAxisValue(MotionEvent.AXIS_RZ);
            lt = Math.max(e.getAxisValue(MotionEvent.AXIS_LTRIGGER), e.getAxisValue(MotionEvent.AXIS_BRAKE));
            rt = Math.max(e.getAxisValue(MotionEvent.AXIS_RTRIGGER), e.getAxisValue(MotionEvent.AXIS_GAS));
            float hx = e.getAxisValue(MotionEvent.AXIS_HAT_X), hy = e.getAxisValue(MotionEvent.AXIS_HAT_Y);
            hatBits = (hy < -0.5f ? 0x0001 : 0) | (hy > 0.5f ? 0x0002 : 0) | (hx < -0.5f ? 0x0004 : 0) | (hx > 0.5f ? 0x0008 : 0);
            padTouched(e.getDevice());
            return true;
        }
        return super.dispatchGenericMotionEvent(e);
    }

    void padTouched(InputDevice dev) {
        padLast = System.currentTimeMillis();
        // el control de PS4 tambien aparece como "touchpad": me quedo con el nombre del control
        if (dev != null && (dev.getSources() & InputDevice.SOURCE_GAMEPAD) == InputDevice.SOURCE_GAMEPAD) padName = dev.getName();
        padDirty = true;
        padStart();
    }

    static String f(float v) {
        return String.format(java.util.Locale.US, "%.3f", v);
    }

    String padHost() {
        try {
            String base = loadedBase.length() > 0 ? loadedBase : panelUrl();
            return Uri.parse(base).getHost();
        } catch (Exception e) {
            return null;
        }
    }

    /** Manda el estado del control: apenas cambia, y cada 100 ms para avisar que sigue conectado. */
    void padLoop() {
        DatagramSocket sock = null;
        try {
            sock = new DatagramSocket();
            long lastSend = 0, lastCheck = 0;
            boolean connected = true;
            while (appVisible && (connected || System.currentTimeMillis() - padLast < 5000)) {
                if (System.currentTimeMillis() - lastCheck > 1000) {   // una vez por segundo me fijo si el control sigue conectado
                    connected = padConnected();
                    lastCheck = System.currentTimeMillis();
                }
                long now = System.currentTimeMillis();
                if (padDirty || now - lastSend > 100) {
                    padDirty = false;
                    String host = padHost();
                    if (host != null) {
                        String json = "{\"k\":" + JSONObject.quote(prefs.getString("pin", "")) + ",\"s\":" + (++padSeq)
                                + ",\"n\":" + JSONObject.quote(padName)
                                + ",\"b\":" + (padButtons | hatBits)
                                + ",\"lx\":" + f(lx) + ",\"ly\":" + f(ly) + ",\"rx\":" + f(rx) + ",\"ry\":" + f(ry)
                                + ",\"lt\":" + f(Math.max(lt, l2 ? 1f : 0f)) + ",\"rt\":" + f(Math.max(rt, r2 ? 1f : 0f)) + "}";
                        byte[] b = json.getBytes("UTF-8");
                        sock.send(new DatagramPacket(b, b.length, InetAddress.getByName(host), PAD_PORT));
                    }
                    lastSend = now;
                }
                Thread.sleep(4);
            }
        } catch (Exception ignored) {
        } finally {
            if (sock != null) sock.close();
        }
    }

    void padBye() {
        final String host = padHost();
        if (host == null) return;
        padLast = 0;
        new Thread(new Runnable() {
            public void run() {
                try {
                    DatagramSocket sock = new DatagramSocket();
                    byte[] b = ("{\"k\":" + JSONObject.quote(prefs.getString("pin", "")) + ",\"bye\":1}").getBytes("UTF-8");
                    sock.send(new DatagramPacket(b, b.length, InetAddress.getByName(host), PAD_PORT));
                    sock.close();
                } catch (Exception ignored) {
                }
            }
        }).start();
    }
    WebView web;
    String voiceTarget = "";
    String voiceBase = "";
    SharedPreferences prefs;

    @Override
    @SuppressWarnings("deprecation")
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
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(false);
        s.setAllowFileAccessFromFileURLs(false);
        s.setAllowUniversalAccessFromFileURLs(false);
        s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        web.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest req) {
                return !req.isForMainFrame() || !allowsPage(req.getUrl().toString());
            }

            @Override
            public boolean shouldOverrideUrlLoading(WebView view, String url) {
                return !allowsPage(url);
            }

            @Override
            public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest req) {
                String url = req.getUrl().toString();
                if (allowsPage(url) || (!loadedBase.isEmpty() && !req.isForMainFrame()
                        && "GET".equals(req.getMethod()) && PanelAddress.isSpotifyArtwork(url))) return null;
                return new WebResourceResponse("text/plain", "utf-8", 403, "Forbidden",
                        java.util.Collections.emptyMap(), new ByteArrayInputStream(new byte[0]));
            }

            @Override
            public void onPageStarted(WebView view, String url, Bitmap icon) {
                if (!allowsPage(url)) view.stopLoading();
            }

            @Override
            public void onReceivedError(WebView view, WebResourceRequest req, WebResourceError err) {
                if (req.isForMainFrame() && PanelAddress.sameOrigin(loadedBase, req.getUrl().toString())) {
                    showSetup(tr("No pude conectar con la compu", "Couldn't connect to the PC", "Não consegui conectar ao PC"));
                }
            }

            @Override
            public void onReceivedError(WebView view, int code, String desc, String url) {
                if (Build.VERSION.SDK_INT < 23 && PanelAddress.sameOrigin(loadedBase, url)) {
                    showSetup(tr("No pude conectar con la compu", "Couldn't connect to the PC", "Não consegui conectar ao PC"));
                }
            }
        });

        setContentView(web);
        hideBars();
        loadPanel();
    }

    String panelUrl() {
        return prefs.getString("url", DEFAULT_URL);
    }

    static boolean isSetupPage(String url) {
        return url != null && (url.equals(SETUP_URL) || url.startsWith(SETUP_URL + "?"));
    }

    boolean allowsPage(String url) {
        String base = loadedBase;
        return base.isEmpty() ? isSetupPage(url) : PanelAddress.sameOrigin(base, url);
    }

    String homePanelUrl(String primary) {
        return PanelAddress.mayUseDiscoveredLan(primary) ? prefs.getString("lanAutoUrl", primary) : primary;
    }

    String tailscaleUrl(String primary) {
        return PanelAddress.usesHttps(primary) ? "" : prefs.getString("url2", "");
    }

    volatile boolean probing = false;
    volatile String loadedBase = "";
    int navigationRevision = 0;
    final Handler handler = new Handler(Looper.getMainLooper());

    /** Si estamos por Tailscale, cada 20 s se fija si volviste a casa y se pasa al Wi-Fi (anda mas rapido). */
    final Runnable homeCheck = new Runnable() {
        public void run() {
            checkHome();
            handler.postDelayed(this, 20000);
        }
    };

    boolean onTailscale() {
        String b = tailscaleUrl(panelUrl());
        return b.length() > 0 && loadedBase.equals(b);
    }

    void checkHome() {
        if (!onTailscale() || probing) return;
        final String home = homePanelUrl(panelUrl());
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
        final String primary = panelUrl(), home = homePanelUrl(primary), remote = tailscaleUrl(primary);
        if (home.isEmpty() && remote.isEmpty()) {
            showSetup(tr("Escribí la dirección que muestra la compu (abrí 127.0.0.1:8770/info en la compu)", "Enter the address shown on the PC (open 127.0.0.1:8770/info on the PC)", "Digite o endereço que aparece no PC (abra 127.0.0.1:8770/info no PC)"));
            return;
        }
        if (probing) return;
        probing = true;
        final int probeRevision = ++navigationRevision;
        new Thread(new Runnable() {
            public void run() {
                String ok = null;
                String[] candidates = primary.equals(home) ? new String[]{home, remote} : new String[]{home, primary, remote};
                for (int round = 0; round < 2 && ok == null; round++) {
                    for (String u : candidates) {
                        if (u.length() > 0 && answers(u, round == 0 ? 1500 : 4000)) { ok = u; break; }
                    }
                }
                final String found = ok;
                runOnUiThread(new Runnable() {
                    public void run() {
                        if (probeRevision != navigationRevision || isDestroyed()) return;
                        probing = false;
                        if (!primary.equals(panelUrl())) {
                            loadPanel();
                            return;
                        }
                        if (found == null) {
                            showSetup(tr("No encuentro la compu. Fijate que esté prendida y conectada (o Tailscale activo si estás afuera).", "Can't find the PC. Check that it's on and connected (or that Tailscale is on if you're away).", "Não encontro o PC. Veja se está ligado e conectado (ou com o Tailscale ativo se estiver fora)."));
                            return;
                        }
                        showPanel(found);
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
            c.setInstanceFollowRedirects(false);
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
        navigationRevision++;
        probing = false;
        loadedBase = "";
        replaceBridge(new SetupBridge());
        web.loadUrl(SETUP_URL + "?e=" + Uri.encode(msg == null ? "" : msg));
    }

    void showPanel(String base) {
        loadedBase = base;
        replaceBridge(new PanelBridge());
        String pin = prefs.getString("pin", "");
        web.loadUrl(base + (pin.isEmpty() ? "" : "?k=" + Uri.encode(pin)));
    }

    void replaceBridge(Object bridge) {
        web.stopLoading();
        web.removeJavascriptInterface("App");
        web.addJavascriptInterface(bridge, "App");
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
        appVisible = true;
        if (padConnected()) { padLast = System.currentTimeMillis(); padStart(); }
    }

    @Override
    protected void onPause() {
        handler.removeCallbacks(homeCheck);
        appVisible = false;
        padBye();   // si salis de la app, el control virtual de la compu se suelta
        web.onPause();
        super.onPause();
    }

    @SuppressWarnings("deprecation")
    @Override
    public void onBackPressed() {
        String u = web.getUrl();
        if (isSetupPage(u)) {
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
        if (voiceBase.isEmpty() || !voiceBase.equals(loadedBase)) return;
        String js = "window.onVoice && window.onVoice(" + JSONObject.quote(text == null ? "" : text) + ","
                + JSONObject.quote(voiceTarget) + "," + JSONObject.quote(err) + ")";
        web.evaluateJavascript(js, null);
    }

    /** Idioma elegido (es, en o pt). Si nunca se eligió, se usa el del celu. */
    String lang() {
        String l = prefs.getString("lang", "");
        if (l.equals("es") || l.equals("en") || l.equals("pt")) return l;
        String sys = java.util.Locale.getDefault().getLanguage();
        return sys.equals("es") ? "es" : sys.equals("pt") ? "pt" : "en";
    }

    void saveLang(String l) {
        if ("es".equals(l) || "en".equals(l) || "pt".equals(l)) prefs.edit().putString("lang", l).apply();
    }

    String tr(String es, String en, String pt) {
        String l = lang();
        return l.equals("en") ? en : l.equals("pt") ? pt : es;
    }

    class SetupBridge {
        @JavascriptInterface
        public String getLang() {
            return lang();
        }

        @JavascriptInterface
        public void setLang(String l) {
            saveLang(l);
        }
        @JavascriptInterface
        public String getUrl() {
            return panelUrl();
        }

        @JavascriptInterface
        public void save(final String input) {
            runOnUiThread(() -> {
                if (!loadedBase.isEmpty()) return;
                String url = PanelAddress.fromInput(input);
                if (url == null) {
                    showSetup(tr("Ingresá la dirección HTTP o HTTPS del panel.", "Enter the panel's HTTP or HTTPS address.", "Digite o endereço HTTP ou HTTPS do painel."));
                    return;
                }
                String previous = panelUrl();
                if (!url.equals(previous)) {
                    SharedPreferences.Editor e = prefs.edit().putString("url", url).remove("lanAutoUrl").remove("url2");
                    if (!PanelAddress.sameOrigin(previous, url)) e.remove("pin");
                    e.apply();
                }
                loadPanel();
            });
        }

        @JavascriptInterface
        public void retry() {
            runOnUiThread(() -> { if (loadedBase.isEmpty()) loadPanel(); });
        }
    }

    /** Funciones que el panel puede usar desde JavaScript (window.App). */
    class PanelBridge {
        @JavascriptInterface
        public String getLang() {
            return lang();
        }

        @JavascriptInterface
        public void setLang(String l) {
            saveLang(l);
        }
        @JavascriptInterface
        public void retry() {
            runOnUiThread(() -> { if (!loadedBase.isEmpty()) loadPanel(); });
        }

        /** Dictado por voz: abre el reconocedor de voz del celu y devuelve el texto a window.onVoice */
        @JavascriptInterface
        public void listen(final String target) {
            runOnUiThread(new Runnable() {
                public void run() {
                    if (loadedBase.isEmpty()) return;
                    voiceTarget = target == null ? "" : target;
                    voiceBase = loadedBase;
                    Intent i = new Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH);
                    i.putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM);
                    String l = lang();
                    i.putExtra(RecognizerIntent.EXTRA_LANGUAGE, l.equals("en") ? "en-US" : l.equals("pt") ? "pt-BR" : "es-AR");
                    i.putExtra(RecognizerIntent.EXTRA_PROMPT, tr("Hablá ahora", "Speak now", "Fale agora"));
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
            return 10;
        }

        /** El panel avisa sus direcciones: la de la red de casa y la de Tailscale (para usarlo desde afuera). */
        @JavascriptInterface
        public void setAddrs(String lan, String tailscale, int port) {
            String base = loadedBase;
            if (base.isEmpty() || PanelAddress.usesHttps(base)) return;
            String home = PanelAddress.discovered(lan, port), remote = PanelAddress.discovered(tailscale, port);
            SharedPreferences.Editor e = prefs.edit();
            if (!home.isEmpty()) e.putString("lanAutoUrl", home);
            if (!remote.isEmpty()) e.putString("url2", remote);
            e.apply();
        }

        /** Se guarda el PIN para no pedirlo de nuevo al entrar por otra direccion. */
        @JavascriptInterface
        public void savePin(String pin) {
            if (!loadedBase.isEmpty() && pin != null && pin.matches("^[0-9]{4,8}$")) prefs.edit().putString("pin", pin).apply();
        }

        /** Nombre del control conectado al celu (vacio si no hay ninguno en uso). */
        @JavascriptInterface
        public String padInfo() {
            return (padConnected() || System.currentTimeMillis() - padLast < 5000) ? (padName.length() > 0 ? padName : "Control") : "";
        }

        /** "casa" o "tailscale": por donde esta conectado ahora (para mostrarlo en el panel). */
        @JavascriptInterface
        public String where() {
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
