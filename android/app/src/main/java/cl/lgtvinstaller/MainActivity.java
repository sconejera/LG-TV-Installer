package cl.lgtvinstaller;

import android.app.Activity;
import android.app.AlertDialog;
import android.os.Bundle;
import android.net.wifi.WifiManager;
import android.text.InputType;
import android.graphics.Color;
import android.view.View;
import android.view.WindowManager;
import android.widget.*;
import com.chaquo.python.Python;
import com.chaquo.python.android.AndroidPlatform;
import com.jcraft.jsch.*;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.atomic.AtomicReference;
import org.json.JSONObject;

public class MainActivity extends Activity {
    private EditText ip;
    private TextView log;
    private ScrollView scroll;
    private Button first, second;
    private volatile String password;
    private volatile String passwordHost;
    private boolean busy;
    private int dp(int n) { return Math.round(n * getResources().getDisplayMetrics().density); }

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setPadding(dp(20),dp(20),dp(20),dp(16));
        root.setBackgroundColor(Color.rgb(16,22,28));
        TextView title = new TextView(this);
        title.setText("LG TV Installer");
        title.setTextSize(27);
        title.setTextColor(Color.WHITE);
        root.addView(title);
        TextView intro = new TextView(this);
        intro.setText("Conecta el teléfono y el televisor a la misma red Wi-Fi.");
        intro.setTextColor(0xffbcc8d1);
        intro.setPadding(0,dp(8),0,dp(12));
        root.addView(intro);
        ip = new EditText(this);
        ip.setSingleLine(true);
        ip.setHint("IP del TV (vacío = detección automática)");
        ip.setInputType(InputType.TYPE_CLASS_PHONE);
        root.addView(ip);
        first = new Button(this);
        first.setText("1 · Root + Homebrew Channel");
        second = new Button(this);
        second.setText("2 · Aplicaciones y optimización");
        root.addView(first);
        root.addView(second);
        TextView label = new TextView(this);
        label.setText("Registro de instalación");
        label.setTextColor(Color.WHITE);
        label.setPadding(0,dp(14),0,dp(6));
        root.addView(label);
        scroll = new ScrollView(this);
        log = new TextView(this);
        log.setTextColor(0xffc9e8d2);
        log.setTextSize(13);
        log.setTextIsSelectable(true);
        scroll.addView(log);
        root.addView(scroll, new LinearLayout.LayoutParams(-1,0,1));
        setContentView(root);
        first.setOnClickListener(v -> startPhase("1"));
        second.setOnClickListener(v -> startPhase("2"));
    }

    private void startPhase(String phase) {
        if (busy) return;
        busy = true;
        first.setEnabled(false); second.setEnabled(false); ip.setEnabled(false);
        log.setText("");
        String address = ip.getText().toString().trim();
        new Thread(() -> {
            WifiManager.MulticastLock lock = null;
            try {
                WifiManager wifi = (WifiManager)getApplicationContext().getSystemService(WIFI_SERVICE);
                if (wifi != null) {
                    lock = wifi.createMulticastLock("LGTVInstaller");
                    lock.acquire();
                }
                if (!Python.isStarted()) Python.start(new AndroidPlatform(getApplicationContext()));
                Python.getInstance().getModule("android_bridge").callAttr("run", this, phase, address);
            } catch (Exception e) {
                appendLog("\nERROR: " + e.getMessage() + "\n");
            } finally {
                if (lock != null && lock.isHeld()) lock.release();
                runOnUiThread(() -> {
                    busy=false; first.setEnabled(true); second.setEnabled(true); ip.setEnabled(true);
                });
            }
        }, "LGInstaller").start();
    }

    public void appendLog(String text) {
        runOnUiThread(() -> {
            log.append(text);
            scroll.post(() -> scroll.fullScroll(View.FOCUS_DOWN));
        });
    }

    public String prompt(String message, boolean secret) throws InterruptedException {
        CountDownLatch latch = new CountDownLatch(1);
        AtomicReference<String> value = new AtomicReference<>();
        runOnUiThread(() -> {
            EditText entry = new EditText(this);
            entry.setSingleLine(true);
            entry.setInputType(secret ? InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD : InputType.TYPE_CLASS_TEXT);
            AlertDialog dialog = new AlertDialog.Builder(this).setMessage(message).setView(entry)
                .setPositiveButton("Continuar", (d,w) -> {value.set(entry.getText().toString()); latch.countDown();})
                .setNegativeButton("Cancelar", (d,w) -> latch.countDown()).create();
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
            if (!host.equals(passwordHost)) { password = null; passwordHost = host; }
            if (password != null) session.setPassword(password);
            session.setUserInfo(new UserInfo() {
                public String getPassphrase() { return null; }
                public String getPassword() { return password; }
                public boolean promptPassphrase(String m) { return false; }
                public boolean promptPassword(String m) {
                    if (silent) return false;
                    try { password = prompt("Contraseña SSH root de " + host, true); return password != null; }
                    catch (InterruptedException e) { Thread.currentThread().interrupt(); return false; }
                }
                public boolean promptYesNo(String m) {
                    if (silent) return false;
                    try { String answer = prompt(m + "\nEscribe S para aceptar.", false); return "S".equalsIgnoreCase(answer); }
                    catch (InterruptedException e) { Thread.currentThread().interrupt(); return false; }
                }
                public void showMessage(String m) { if (!silent) appendLog(m + "\n"); }
            });
            session.connect(8000);
            channel = (ChannelExec)session.openChannel("exec");
            channel.setCommand(command);
            channel.setInputStream(null);
            channel.setOutputStream(out);
            channel.setErrStream(err);
            channel.connect(8000);
            long deadline = System.currentTimeMillis() + 900000L;
            while (!channel.isClosed()) {
                if (System.currentTimeMillis() > deadline) throw new IOException("Tiempo de espera SSH agotado");
                Thread.sleep(150);
            }
            code = channel.getExitStatus();
        } catch (Exception e) {
            if (!silent) appendLog("SSH: " + e.getMessage() + "\n");
            if (e instanceof JSchException && String.valueOf(e.getMessage()).contains("Auth fail")) password=null;
        } finally {
            if (channel != null) channel.disconnect();
            if (session != null) session.disconnect();
        }
        return new JSONObject().put("returncode",code)
            .put("stdout",out.toString("UTF-8")).put("stderr",err.toString("UTF-8")).toString();
    }
}
