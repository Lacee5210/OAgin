package com.oagin.doom3bfg.runtime;

import android.Manifest;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.media.AudioAttributes;
import android.media.AudioManager;
import android.media.AudioFormat;
import android.media.AudioTrack;
import android.net.Uri;
import android.os.Build;
import android.os.Handler;
import android.os.Looper;
import android.view.inputmethod.InputMethodManager;
import android.view.PointerIcon;
import android.view.View;
import android.widget.Toast;

import com.oagin.doom3bfg.BfgDiagnostics;
import com.oagin.doom3bfg.Doom3BfgActivity;
import com.oagin.touchcontrols.OaginTouchControlsView;

import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.util.ArrayDeque;
import java.util.Queue;

/**
 * Implements every callback looked up by q3e.c. Keep these method names and
 * descriptors synchronized with the native JNI contract.
 */
public final class Q3ECallbackObj {
    private static final int SAMPLE_RATE = 44100;
    private final Doom3BfgActivity activity;
    private final Handler main = new Handler(Looper.getMainLooper());
    private final Queue<Runnable> events = new ArrayDeque<>();
    private AudioTrack audioTrack;
    private volatile int state;

    public Q3ECallbackObj(Doom3BfgActivity activity) {
        this.activity = activity;
    }

    public synchronized void init(int bufferBytes) {
        releaseAudio();
        BfgDiagnostics.info(activity, "BFG_AUDIO_INIT_REQUESTED", "requestedBufferBytes=" + bufferBytes);
        try {
            int minimum = AudioTrack.getMinBufferSize(SAMPLE_RATE,
                    AudioFormat.CHANNEL_OUT_STEREO, AudioFormat.ENCODING_PCM_16BIT);
            if (minimum <= 0) minimum = 32768;
            int bufferSize = Math.max(minimum * 2, Math.max(4096, bufferBytes));
            AudioAttributes attributes = new AudioAttributes.Builder()
                    .setUsage(AudioAttributes.USAGE_GAME)
                    .setContentType(AudioAttributes.CONTENT_TYPE_MUSIC)
                    .build();
            AudioFormat format = new AudioFormat.Builder()
                    .setSampleRate(SAMPLE_RATE)
                    .setChannelMask(AudioFormat.CHANNEL_OUT_STEREO)
                    .setEncoding(AudioFormat.ENCODING_PCM_16BIT)
                    .build();
            audioTrack = new AudioTrack(attributes, format, bufferSize,
                    AudioTrack.MODE_STREAM, AudioManager.AUDIO_SESSION_ID_GENERATE);
            if (audioTrack.getState() == AudioTrack.STATE_INITIALIZED) {
                audioTrack.play();
                BfgDiagnostics.info(activity, "BFG_AUDIO_INITIALIZED",
                        "sampleRate=" + SAMPLE_RATE + " bufferBytes=" + bufferSize);
            } else {
                BfgDiagnostics.warn(activity, "BFG_AUDIO_INITIALIZATION_REJECTED",
                        "state=" + audioTrack.getState() + " bufferBytes=" + bufferSize);
                releaseAudio();
            }
        } catch (RuntimeException error) {
            BfgDiagnostics.error(activity, "BFG_AUDIO_INITIALIZATION_FAILED",
                    "requestedBufferBytes=" + bufferBytes, error);
            releaseAudio();
        }
    }

    public synchronized int writeAudio(ByteBuffer data, int offset, int length) {
        if (audioTrack == null || data == null || length == 0) return 0;
        if (length < 0 || offset < 0) {
            try { audioTrack.flush(); } catch (IllegalStateException ignored) { }
            return 0;
        }
        int start = Math.min(offset, data.limit());
        int count = Math.min(length, data.limit() - start);
        if (count <= 0) return 0;
        ByteBuffer view = data.duplicate();
        view.position(start);
        view.limit(start + count);
        try {
            return audioTrack.write(view, count, AudioTrack.WRITE_BLOCKING);
        } catch (IllegalStateException error) {
            return 0;
        }
    }

    public synchronized int writeAudio_array(byte[] data, int offset, int length) {
        if (audioTrack == null || data == null || length == 0) return 0;
        if (length < 0 || offset < 0) {
            try { audioTrack.flush(); } catch (IllegalStateException ignored) { }
            return 0;
        }
        if (offset >= data.length) return 0;
        int count = Math.min(length, data.length - offset);
        try {
            return audioTrack.write(data, offset, count, AudioTrack.WRITE_BLOCKING);
        } catch (IllegalStateException error) {
            return 0;
        }
    }

    public void setState(int value) {
        int previous = state;
        state = value;
        if (previous != value) {
            BfgDiagnostics.info(activity, "BFG_NATIVE_GAME_STATE",
                    "previous=" + previous + " current=" + value
                            + " gameplayMode=" + ((value & 2) != 0));
        }
        OaginTouchControlsView.setGameplayModeForActiveView((value & 2) != 0);
        activity.onNativeGameStateChanged(value);
    }

    public int PullEvent(int ignoredType) {
        Runnable action;
        synchronized (events) { action = events.poll(); }
        if (action != null) action.run();
        return action == null ? 0 : 1;
    }

    public void GrabMouse(boolean enabled) {
        OaginTouchControlsView.setGameplayModeForActiveView(enabled);
    }

    public void SetupSmoothJoystick(boolean enabled) { }

    public void CopyToClipboard(String value) {
        main.post(() -> {
            ClipboardManager manager = (ClipboardManager) activity.getSystemService(Context.CLIPBOARD_SERVICE);
            if (manager != null) manager.setPrimaryClip(ClipData.newPlainText("DOOM 3 BFG", value == null ? "" : value));
        });
    }

    public String GetClipboardText() {
        ClipboardManager manager = (ClipboardManager) activity.getSystemService(Context.CLIPBOARD_SERVICE);
        if (manager == null || !manager.hasPrimaryClip()) return "";
        ClipData clip = manager.getPrimaryClip();
        if (clip == null || clip.getItemCount() == 0 || clip.getItemAt(0) == null) return "";
        CharSequence text = clip.getItemAt(0).coerceToText(activity);
        return text == null ? "" : text.toString();
    }

    public void ShowToast(String value) {
        main.post(() -> Toast.makeText(activity, value == null ? "" : value, Toast.LENGTH_SHORT).show());
    }

    public void OpenVKB() {
        main.post(() -> {
            View view = activity.getInputAnchor();
            if (view == null) return;
            view.requestFocus();
            InputMethodManager manager = (InputMethodManager) activity.getSystemService(Context.INPUT_METHOD_SERVICE);
            if (manager != null) manager.showSoftInput(view, InputMethodManager.SHOW_IMPLICIT);
        });
    }

    public void CloseVKB() {
        main.post(() -> {
            View view = activity.getInputAnchor();
            if (view == null) return;
            InputMethodManager manager = (InputMethodManager) activity.getSystemService(Context.INPUT_METHOD_SERVICE);
            if (manager != null) manager.hideSoftInputFromWindow(view.getWindowToken(), 0);
        });
    }

    public void OpenURL(String value) {
        if (value == null || value.trim().isEmpty()) return;
        main.post(() -> {
            try {
                Intent intent = new Intent(Intent.ACTION_VIEW, Uri.parse(value));
                intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                activity.startActivity(intent);
            } catch (Exception ignored) { }
        });
    }

    public int OpenDialog(String title, String message, String[] choices) {
        main.post(() -> {
            String[] options = choices == null ? new String[0] : choices.clone();
            new android.app.AlertDialog.Builder(activity)
                    .setTitle(title == null ? "DOOM 3 BFG" : title)
                    .setMessage(message == null ? "" : message)
                    .setItems(options, (dialog, which) -> { })
                    .setPositiveButton(android.R.string.ok, null)
                    .show();
        });
        return -1;
    }

    public void Finish() {
        main.post(activity::finish);
    }

    public boolean Backtrace(int signalNumber, int processId, int threadId,
                             int solutionMask, String[] frames) {
        // q3e.c forwards (signal number, PID, TID, unwind-solution mask, frames).
        StringBuilder details = new StringBuilder("signal=").append(signalNumber)
                .append(" pid=").append(processId)
                .append(" tid=").append(threadId)
                .append(" solutionMask=0x").append(Integer.toHexString(solutionMask));
        if (frames != null) {
            int count = Math.min(frames.length, 16);
            for (int i = 0; i < count; i++) {
                if (frames[i] != null && !frames[i].isEmpty()) details.append(" frame").append(i)
                        .append("=").append(frames[i]);
            }
        }
        BfgDiagnostics.error(activity, "BFG_NATIVE_BACKTRACE", details.toString(), null);
        return false;
    }

    public void ShowCursor(boolean visible) {
        if (Build.VERSION.SDK_INT >= 24) {
            main.post(() -> {
                View view = activity.getRenderView();
                if (view != null) view.setPointerIcon(PointerIcon.getSystemIcon(activity,
                        visible ? PointerIcon.TYPE_DEFAULT : PointerIcon.TYPE_NULL));
            });
        }
    }

    public String CopyDLLToCache(String source, String destination) {
        if (source == null || destination == null || destination.contains("/") || destination.contains("\\")
                || destination.equals(".") || destination.equals("..")) return null;
        File input = new File(source);
        if (!input.isFile() || !input.canRead()) return null;
        File output = new File(activity.getCacheDir(), destination);
        try (FileInputStream in = new FileInputStream(input);
             FileOutputStream out = new FileOutputStream(output)) {
            byte[] buffer = new byte[65536];
            int count;
            while ((count = in.read(buffer)) != -1) if (count > 0) out.write(buffer, 0, count);
            out.flush();
            return output.getAbsolutePath();
        } catch (IOException error) {
            return null;
        }
    }

    public boolean RequestPermission(String permission, int requestCode) {
        if (permission == null || permission.isEmpty()) return false;
        if (Build.VERSION.SDK_INT < 23) return true;
        try {
            return activity.checkSelfPermission(permission) == PackageManager.PERMISSION_GRANTED;
        } catch (RuntimeException error) {
            return false;
        }
    }

    public synchronized void shutdown() {
        releaseAudio();
    }

    private void releaseAudio() {
        if (audioTrack == null) return;
        try { audioTrack.pause(); } catch (IllegalStateException ignored) { }
        try { audioTrack.flush(); } catch (IllegalStateException ignored) { }
        try { audioTrack.release(); } catch (IllegalStateException ignored) { }
        audioTrack = null;
    }
}
