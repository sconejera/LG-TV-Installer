package cl.lgtvinstaller;

import android.app.Activity;
import android.app.AlertDialog;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.net.wifi.WifiManager;
import android.os.Bundle;
import android.text.InputType;
import android.view.Gravity;
import android.view.View;
import android.view.WindowManager;
import android.widget.*;
import com.chaquo.python.Python;
import com.chaquo.python.android.AndroidPlatform;
import com.jcraft.jsch.*;
import java.io.*;
import java.util.HashMap;
import java.util.Locale;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.atomic.AtomicReference;
import org.json.JSONObject;
import org.json.JSONArray;

public class MainActivity extends Activity {

    private EditText ipField;
    private TextView logView;
    private ScrollView logScroll;
    private LinearLayout phase1Btn, phase2Btn;
    private TextView phase1Title, phase1Sub, phase2Title, phase2Sub;
    private Button langEs, langEn;
    private TextView sshHint, disclaimer;
    private TextView appsTitle;
    private LinearLayout appsContainer;
    private volatile String password;
    private volatile String passwordHost;
    private boolean busy;
    private String lang;

    /* -- i18n ----------------------------------------------- */

    private static final HashMap<String, HashMap<String, String>> S = new HashMap<>();
    private static final String[][] APPS = {
        {"Luma",
         "Cambia la pantalla de inicio del televisor por una interfaz alternativa.",
         "Replace the TV home screen with an alternative interface."},
        {"Home Chooser",
         "Permite elegir qué pantalla de inicio se abre con el botón Home.",
         "Choose which home screen opens with the Home button."},
        {"YouTube Cobalt AdFree",
         "Mira YouTube con una interfaz para TV sin anuncios del cliente.",
         "Watch YouTube with an ad-free TV client."},
        {"Xuper",
         "Reproduce contenido multimedia en el televisor.",
         "Play multimedia content on your TV."},
        {"StremCompat",
         "Organiza y reproduce películas y series mediante Stremio para webOS.",
         "Organize and play movies and series with Stremio for webOS."},
        {"Hearth",
         "Otra pantalla de inicio personalizada para tu televisor.",
         "Another customizable home screen for your TV."},
        {"Chromium",
         "Navega por sitios web desde el televisor.",
         "Browse websites on your TV."},
        {"YTNative",
         "Cliente nativo de YouTube de alto rendimiento para webOS.",
         "High-performance native YouTube client for webOS."},
    };

    static {
        HashMap<String, String> es = new HashMap<>();
        HashMap<String, String> en = new HashMap<>();
        es.put("ip_hint",    "IP del TV (vac\u00edo = detecci\u00f3n autom\u00e1tica)");
        en.put("ip_hint",    "TV IP (empty = auto-detect)");
        es.put("ssh_hint",   "Contrase\u00f1a SSH: alpine");
        en.put("ssh_hint",   "SSH password: alpine");
        es.put("disclaimer", "AVISO: Este software modifica el sistema del televisor.\nUso bajo tu propia responsabilidad.");
        en.put("disclaimer", "NOTICE: This software modifies the TV's OS.\nUse at your own risk.");
        es.put("phase1",     "\ud83d\udd13 Root + Homebrew");
        en.put("phase1",     "\ud83d\udd13 Root + Homebrew");
        es.put("phase1_sub", "Libera tu TV en un paso");
        en.put("phase1_sub", "Root your TV in one step");
        es.put("phase2",     "\ud83d\udce6 Instalar Apps");
        en.put("phase2",     "\ud83d\udce6 Install Apps");
        es.put("phase2_sub", "Elige las apps que quieres instalar");
        en.put("phase2_sub", "Choose the apps you want to install");
        es.put("apps_title", "8 aplicaciones disponibles");
        en.put("apps_title", "8 available apps");
        es.put("apps_select", "Selecciona las aplicaciones");
        en.put("apps_select", "Select apps");
        es.put("install", "Instalar");
        en.put("install", "Install");
        es.put("oyg_description", "Own Your Glass (optimización) — Reduce publicidad, rastreo y procesos innecesarios del sistema.");
        en.put("oyg_description", "Own Your Glass (optimization) — Reduces system ads, tracking and unnecessary processes.");
        es.put("apps_none", "No seleccionaste ninguna aplicación ni optimización.");
        en.put("apps_none", "No apps or optimization selected.");
        es.put("ok",         "Continuar");
        en.put("ok",         "Continue");
        es.put("cancel",     "Cancelar");
        en.put("cancel",     "Cancel");
        es.put("ssh_pass",   "Contrase\u00f1a SSH root de ");
        en.put("ssh_pass",   "SSH root password for ");
        es.put("ssh_accept", "\nEscribe S o Y para aceptar.");
        en.put("ssh_accept", "\nType Y or S to accept.");
        S.put("es", es);
        S.put("en", en);
    }

    private int dp(int n) {
        return Math.round(n * getResources().getDisplayMetrics().density);
    }

    private String t(String key) { return S.get(lang).get(key); }

    /* -- Drawables ----------------------------------------- */

    private GradientDrawable rounded(int color, int radiusDp) {
        GradientDrawable d = new GradientDrawable();
        d.setColor(color);
        d.setCornerRadius(dp(radiusDp));
        return d;
    }

    private GradientDrawable card(int radiusDp) {
        GradientDrawable d = new GradientDrawable();
        d.setColor(0xFF1A2332);
        d.setCornerRadius(dp(radiusDp));
        d.setStroke(dp(1), 0xFF2A3442);
        return d;
    }

    /* -- UI ------------------------------------------------ */

    @Override
    public void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        lang = "es".equals(Locale.getDefault().getLanguage()) ? "es" : "en";

        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setPadding(dp(16), dp(16), dp(16), dp(12));
        root.setBackgroundColor(0xFF101620);

        /* 1. Logo card */
        LinearLayout logoCard = new LinearLayout(this);
        logoCard.setOrientation(LinearLayout.VERTICAL);
        logoCard.setGravity(Gravity.CENTER);
        logoCard.setBackground(rounded(0xFF1A2332, 12));
        logoCard.setPadding(dp(16), dp(14), dp(16), dp(14));

        TextView brand = new TextView(this);
        brand.setText("S C O N E L @ B S");
        brand.setTextSize(20);
        brand.setTypeface(Typeface.MONOSPACE, Typeface.BOLD);
        brand.setTextColor(Color.WHITE);
        brand.setGravity(Gravity.CENTER);
        logoCard.addView(brand);

        TextView title = new TextView(this);
        title.setText("LG TV Installer");
        title.setTextSize(24);
        title.setTextColor(Color.WHITE);
        title.setGravity(Gravity.CENTER);
        title.setPadding(0, dp(2), 0, 0);
        logoCard.addView(title);

        root.addView(logoCard, new LinearLayout.LayoutParams(-1, -2));

        /* 2. Language selector */
        LinearLayout langRow = new LinearLayout(this);
        langRow.setOrientation(LinearLayout.HORIZONTAL);
        langRow.setGravity(Gravity.CENTER);
        LinearLayout.LayoutParams langRowLp = new LinearLayout.LayoutParams(-1, -2);
        langRowLp.topMargin = dp(10);
        root.addView(langRow, langRowLp);

        langEs = new Button(this);
        langEs.setText("ES");
        langEs.setAllCaps(false);
        langEs.setTextSize(14);
        langEn = new Button(this);
        langEn.setText("EN");
        langEn.setAllCaps(false);
        langEn.setTextSize(14);

        LinearLayout.LayoutParams lbLp = new LinearLayout.LayoutParams(dp(72), dp(38));
        lbLp.setMargins(dp(4), 0, dp(4), 0);
        langRow.addView(langEs, lbLp);
        langRow.addView(langEn, new LinearLayout.LayoutParams(lbLp));

        langEs.setOnClickListener(v -> { lang = "es"; updateLanguage(); });
        langEn.setOnClickListener(v -> { lang = "en"; updateLanguage(); });

        /* 3. IP field */
        ipField = new EditText(this);
        ipField.setSingleLine(true);
        ipField.setInputType(InputType.TYPE_CLASS_PHONE);
        ipField.setTextColor(Color.WHITE);
        ipField.setHintTextColor(0xFF78909C);
        ipField.setBackground(card(8));
        ipField.setPadding(dp(14), dp(10), dp(14), dp(10));
        ipField.setTextSize(15);
        LinearLayout.LayoutParams ipLp = new LinearLayout.LayoutParams(-1, -2);
        ipLp.topMargin = dp(10);
        root.addView(ipField, ipLp);

        /* 4. SSH hint */
        sshHint = new TextView(this);
        sshHint.setTextColor(0xFF78909C);
        sshHint.setTextSize(12);
        sshHint.setPadding(dp(2), dp(4), 0, 0);
        root.addView(sshHint);

        /* 5. Disclaimer */
        disclaimer = new TextView(this);
        disclaimer.setTextColor(0xFF78909C);
        disclaimer.setTextSize(11);
        disclaimer.setPadding(dp(2), dp(2), 0, 0);
        root.addView(disclaimer);

        /* 6. Phase 1 button */
        phase1Btn = new LinearLayout(this);
        phase1Btn.setOrientation(LinearLayout.VERTICAL);
        phase1Btn.setGravity(Gravity.CENTER);
        phase1Btn.setBackground(rounded(0xFF1E88E5, 12));
        phase1Btn.setPadding(dp(16), dp(12), dp(16), dp(12));
        phase1Btn.setClickable(true);
        phase1Btn.setFocusable(true);

        phase1Title = new TextView(this);
        phase1Title.setTextSize(17);
        phase1Title.setTypeface(null, Typeface.BOLD);
        phase1Title.setTextColor(Color.WHITE);
        phase1Title.setGravity(Gravity.CENTER);
        phase1Btn.addView(phase1Title);

        phase1Sub = new TextView(this);
        phase1Sub.setTextSize(12);
        phase1Sub.setTextColor(0xBBFFFFFF);
        phase1Sub.setGravity(Gravity.CENTER);
        phase1Btn.addView(phase1Sub);

        LinearLayout.LayoutParams p1Lp = new LinearLayout.LayoutParams(-1, -2);
        p1Lp.topMargin = dp(10);
        root.addView(phase1Btn, p1Lp);
        phase1Btn.setOnClickListener(v -> startPhase("1"));

        /* 7. Phase 2 button */
        phase2Btn = new LinearLayout(this);
        phase2Btn.setOrientation(LinearLayout.VERTICAL);
        phase2Btn.setGravity(Gravity.CENTER);
        phase2Btn.setBackground(rounded(0xFF43A047, 12));
        phase2Btn.setPadding(dp(16), dp(12), dp(16), dp(12));
        phase2Btn.setClickable(true);
        phase2Btn.setFocusable(true);

        phase2Title = new TextView(this);
        phase2Title.setTextSize(17);
        phase2Title.setTypeface(null, Typeface.BOLD);
        phase2Title.setTextColor(Color.WHITE);
        phase2Title.setGravity(Gravity.CENTER);
        phase2Btn.addView(phase2Title);

        phase2Sub = new TextView(this);
        phase2Sub.setTextSize(12);
        phase2Sub.setTextColor(0xBBFFFFFF);
        phase2Sub.setGravity(Gravity.CENTER);
        phase2Btn.addView(phase2Sub);

        LinearLayout.LayoutParams p2Lp = new LinearLayout.LayoutParams(-1, -2);
        p2Lp.topMargin = dp(8);
        root.addView(phase2Btn, p2Lp);
        phase2Btn.setOnClickListener(v -> showAppsDialog());

        /* 8. Apps card */
        LinearLayout appsCard = new LinearLayout(this);
        appsCard.setOrientation(LinearLayout.VERTICAL);
        appsCard.setBackground(card(8));
        appsCard.setPadding(dp(12), dp(10), dp(12), dp(10));

        appsTitle = new TextView(this);
        appsTitle.setTextSize(14);
        appsTitle.setTypeface(null, Typeface.BOLD);
        appsTitle.setTextColor(Color.WHITE);
        appsCard.addView(appsTitle);

        appsContainer = new LinearLayout(this);
        appsContainer.setOrientation(LinearLayout.VERTICAL);
        appsContainer.setPadding(0, dp(4), 0, 0);
        appsCard.addView(appsContainer);

        LinearLayout.LayoutParams acLp = new LinearLayout.LayoutParams(-1, -2);
        acLp.topMargin = dp(10);
        root.addView(appsCard, acLp);

        /* 9. Log area */
        logScroll = new ScrollView(this);
        logScroll.setBackground(rounded(0xFF0D1117, 8));
        logScroll.setPadding(dp(10), dp(8), dp(10), dp(8));

        logView = new TextView(this);
        logView.setTextColor(0xFFC9E8D2);
        logView.setTextSize(13);
        logView.setTypeface(Typeface.MONOSPACE);
        logView.setTextIsSelectable(true);
        logScroll.addView(logView);

        LinearLayout.LayoutParams logLp = new LinearLayout.LayoutParams(-1, 0, 1);
        logLp.topMargin = dp(10);
        root.addView(logScroll, logLp);

        setContentView(root);
        updateLanguage();
    }

    private void updateLanguage() {
        ipField.setHint(t("ip_hint"));
        sshHint.setText(t("ssh_hint"));
        disclaimer.setText(t("disclaimer"));
        phase1Title.setText(t("phase1"));
        phase1Sub.setText(t("phase1_sub"));
        phase2Title.setText(t("phase2"));
        phase2Sub.setText(t("phase2_sub"));
        appsTitle.setText(t("apps_title"));

        appsContainer.removeAllViews();
        boolean isEs = "es".equals(lang);
        for (String[] app : APPS) {
            TextView tv = new TextView(this);
            tv.setText("\u00b7  " + app[0] + " \u2014  " + (isEs ? app[1] : app[2]));
            tv.setTextColor(0xFFB0BEC5);
            tv.setTextSize(12);
            tv.setPadding(0, dp(1), 0, dp(1));
            appsContainer.addView(tv);
        }

        styleLangButton(langEs, "es".equals(lang));
        styleLangButton(langEn, "en".equals(lang));
    }

    private void styleLangButton(Button btn, boolean selected) {
        btn.setBackground(rounded(selected ? 0xFF1E88E5 : 0xFF2A3442, 8));
        btn.setTextColor(selected ? Color.WHITE : 0xFF78909C);
    }

    /* -- Phase execution ----------------------------------- */

    private void showAppsDialog() {
        if (busy) return;
        String[] labels = new String[APPS.length + 1];
        boolean[] checked = new boolean[labels.length];
        java.util.Arrays.fill(checked, true);
        int description = "es".equals(lang) ? 1 : 2;
        for (int i = 0; i < APPS.length; i++) {
            labels[i] = APPS[i][0] + "\n" + APPS[i][description];
        }
        labels[APPS.length] = t("oyg_description");
        new AlertDialog.Builder(this)
            .setTitle(t("apps_select"))
            .setMultiChoiceItems(labels, checked, (dialog, which, value) -> checked[which] = value)
            .setPositiveButton(t("install"), (dialog, which) -> {
                JSONArray selected = new JSONArray();
                for (int i = 0; i < APPS.length; i++) {
                    if (checked[i]) selected.put(APPS[i][0]);
                }
                boolean optimize = checked[APPS.length];
                if (selected.length() == 0 && !optimize) {
                    Toast.makeText(this, t("apps_none"), Toast.LENGTH_SHORT).show();
                    return;
                }
                startPhase("2", selected.toString(), optimize);
            })
            .setNegativeButton(t("cancel"), null)
            .show();
    }

    private void startPhase(String phase) {
        startPhase(phase, "[]", true);
    }

    private void startPhase(String phase, String selected, boolean optimize) {
        if (busy) return;
        busy = true;
        setButtonsEnabled(false);
        logView.setText("");
        String address = ipField.getText().toString().trim();
        String currentLang = lang;
        new Thread(() -> {
            WifiManager.MulticastLock lock = null;
            try {
                WifiManager wifi = (WifiManager) getApplicationContext().getSystemService(WIFI_SERVICE);
                if (wifi != null) {
                    lock = wifi.createMulticastLock("LGTVInstaller");
                    lock.acquire();
                }
                if (!Python.isStarted()) Python.start(new AndroidPlatform(getApplicationContext()));
                Python.getInstance().getModule("android_bridge")
                    .callAttr("run", this, phase, address, currentLang, selected, optimize);
            } catch (Exception e) {
                appendLog("\nERROR: " + e.getMessage() + "\n");
            } finally {
                if (lock != null && lock.isHeld()) lock.release();
                runOnUiThread(() -> { busy = false; setButtonsEnabled(true); });
            }
        }, "LGInstaller").start();
    }

    private void setButtonsEnabled(boolean enabled) {
        phase1Btn.setEnabled(enabled);
        phase1Btn.setAlpha(enabled ? 1f : 0.5f);
        phase2Btn.setEnabled(enabled);
        phase2Btn.setAlpha(enabled ? 1f : 0.5f);
        ipField.setEnabled(enabled);
        langEs.setEnabled(enabled);
        langEn.setEnabled(enabled);
    }

    /* -- UI callbacks (called from Python thread) --------- */

    public void appendLog(String text) {
        runOnUiThread(() -> {
            logView.append(text);
            logScroll.post(() -> logScroll.fullScroll(View.FOCUS_DOWN));
        });
    }

    public String prompt(String message, boolean secret) throws InterruptedException {
        CountDownLatch latch = new CountDownLatch(1);
        AtomicReference<String> value = new AtomicReference<>();
        runOnUiThread(() -> {
            EditText entry = new EditText(this);
            entry.setSingleLine(true);
            entry.setInputType(secret
                ? InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD
                : InputType.TYPE_CLASS_TEXT);
            AlertDialog dialog = new AlertDialog.Builder(this)
                .setMessage(message).setView(entry)
                .setPositiveButton(t("ok"), (d, w) -> {
                    value.set(entry.getText().toString());
                    latch.countDown();
                })
                .setNegativeButton(t("cancel"), (d, w) -> latch.countDown())
                .create();
            dialog.setOnCancelListener(d -> latch.countDown());
            dialog.show();
        });
        latch.await();
        return value.get();
    }

    public String ssh(String host, String command, boolean silent) throws Exception {
        Session session = null;
        ChannelExec channel = null;
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        ByteArrayOutputStream err = new ByteArrayOutputStream();
        int code = 255;
        try {
            JSch jsch = new JSch();
            File known = new File(getFilesDir(), "known_hosts");
            if (!known.exists()) known.createNewFile();
            jsch.setKnownHosts(known.getAbsolutePath());
            session = jsch.getSession("root", host, 22);
            session.setConfig("StrictHostKeyChecking", "ask");
            session.setConfig("PreferredAuthentications", "password,keyboard-interactive");
            if (!host.equals(passwordHost)) { password = "alpine"; passwordHost = host; }
            session.setConfig("MaxAuthTries", "1");
            if (password != null) session.setPassword(password);
            session.setUserInfo(new UserInfo() {
                public String getPassphrase() { return null; }
                public String getPassword() { return password; }
                public boolean promptPassphrase(String m) { return false; }
                public boolean promptPassword(String m) {
                    if (silent) return false;
                    try {
                        password = prompt(t("ssh_pass") + host, true);
                        return password != null;
                    } catch (InterruptedException e) {
                        Thread.currentThread().interrupt();
                        return false;
                    }
                }
                public boolean promptYesNo(String m) {
                    // Igual que accept-new de OpenSSH: primera conexión, no reemplazar claves conocidas.
                    if (m.startsWith("The authenticity of host ")) return true;
                    if (silent) return false;
                    try {
                        String answer = prompt(m + t("ssh_accept"), false);
                        return "S".equalsIgnoreCase(answer) || "Y".equalsIgnoreCase(answer);
                    } catch (InterruptedException e) {
                        Thread.currentThread().interrupt();
                        return false;
                    }
                }
                public void showMessage(String m) { if (!silent) appendLog(m + "\n"); }
            });
            session.connect(8000);
            channel = (ChannelExec) session.openChannel("exec");
            channel.setCommand(command);
            channel.setInputStream(null);
            channel.setOutputStream(out);
            channel.setErrStream(err);
            channel.connect(8000);
            long deadline = System.currentTimeMillis() + 900000L;
            while (!channel.isClosed()) {
                if (System.currentTimeMillis() > deadline)
                    throw new IOException("SSH timeout");
                Thread.sleep(150);
            }
            code = channel.getExitStatus();
        } catch (Exception e) {
            String message = String.valueOf(e.getMessage());
            err.write(("SSH: " + message + "\n").getBytes("UTF-8"));
            if (e instanceof JSchException
                    && (message.toLowerCase(Locale.ROOT).contains("auth fail")
                        || message.toLowerCase(Locale.ROOT).contains("auth cancel")))
                password = null;
        } finally {
            if (channel != null) channel.disconnect();
            if (session != null) session.disconnect();
        }
        return new JSONObject()
            .put("returncode", code)
            .put("stdout", out.toString("UTF-8"))
            .put("stderr", err.toString("UTF-8"))
            .toString();
    }
}
