package com.msa.freedoom

import android.content.res.Configuration
import android.os.Bundle
import android.view.KeyEvent
import android.view.ViewGroup
import com.oagin.touchcontrols.OaginTouchControlsView
import com.oagin.gzdoom.sdl2012.SDLActivity

/**
 * The gameplay activity. Since the rebase onto emileb's GZDoom 4.15 mobile
 * port this is a thin subclass of the vendored SDL2 SDLActivity: SDL owns the
 * surface and EGL context, and the engine main loop runs on the SDL thread
 * (SDLOpenTouch.RunApplication -> NativeLib.init, which never returns).
 *
 * Launch contract from the Compose launcher (unchanged): Intent extras
 * "args" (engine command line), "game_path" (Freedoom base dir),
 * "res_div" (resolution divider), "game" (selected IWAD index).
 */
class Game : SDLActivity() {

    override fun getLibraries(): Array<String> = arrayOf(
        "hidapi",
        "saffal",
        "openal",
        "zmusic_uz",
        "touchcontrols",
        "GZDM",
        "uzdoom",
    )

    private var oaginTouchControls: OaginTouchControlsView? = null

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val config = OaginTouchControlsView.Config()
        config.profileId = "gzdoom"
        config.forwardKey = KeyEvent.KEYCODE_W
        config.backwardKey = KeyEvent.KEYCODE_S
        config.leftKey = KeyEvent.KEYCODE_A
        config.rightKey = KeyEvent.KEYCODE_D
        config.jumpKey = 0
        config.useKey = KeyEvent.KEYCODE_SPACE
        config.crouchKey = KeyEvent.KEYCODE_C
        config.reloadKey = KeyEvent.KEYCODE_R
        config.sprintKey = KeyEvent.KEYCODE_SHIFT_LEFT
        config.menuKey = KeyEvent.KEYCODE_ESCAPE
        config.fireMouseMask = 1
        config.aimMouseMask = 2
        config.sensitivity = 1.2f

        val controls = OaginTouchControlsView(this, config,
            object : OaginTouchControlsView.InputSink {
                override fun keyDown(keyCode: Int) { SDLActivity.onNativeKeyDown(keyCode) }
                override fun keyUp(keyCode: Int) { SDLActivity.onNativeKeyUp(keyCode) }
                override fun mouse(buttonState: Int, action: Int, x: Float, y: Float, relative: Boolean) {
                    SDLActivity.onNativeMouse(buttonState, action, x, y, relative)
                }
            })
        oaginTouchControls = controls
        mLayout?.addView(controls, ViewGroup.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT))
    }

    override fun onPause() {
        oaginTouchControls?.releaseAll()
        super.onPause()
    }

    override fun onConfigurationChanged(newConfig: Configuration) {
        super.onConfigurationChanged(newConfig)
        Utils.setImmersionMode(this)
    }

    override fun onWindowFocusChanged(hasFocus: Boolean) {
        super.onWindowFocusChanged(hasFocus)
        Utils.onWindowFocusChanged(this, hasFocus)
    }

    override fun onDestroy() {
        oaginTouchControls?.releaseAll()
        oaginTouchControls = null
        super.onDestroy()
        // The engine cannot re-initialise in the same process (static state,
        // and NativeLib.init never returns); kill the process so the next
        // launch starts clean.
        System.exit(0)
    }
}
