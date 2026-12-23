package com.oagin.touchcontrols;

import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;

/**
 * Tracks which Android touch pointers currently own each synthetic SDL mouse button.
 *
 * The tracker is Android-free so the exact FIRE/AIM edge sequence can be tested on
 * the host JVM. A button is considered pressed while at least one pointer owns it.
 */
final class MouseButtonTracker {
    interface TransitionListener {
        void onTransition(int buttonState, boolean pressed);
    }

    private final Map<Integer, Set<Integer>> pointerOwners = new HashMap<>();
    private int buttonState;

    int getButtonState() {
        return buttonState;
    }

    void setPointerButton(int pointerId, int mask, boolean pressed, TransitionListener listener) {
        if (mask == 0) return;
        if (listener == null) throw new IllegalArgumentException("TransitionListener is required.");

        for (int bit = 1; bit <= 8; bit <<= 1) {
            if ((mask & bit) == 0) continue;
            Set<Integer> owners = pointerOwners.get(bit);
            if (pressed) {
                if (owners == null) {
                    owners = new HashSet<>();
                    pointerOwners.put(bit, owners);
                }
                owners.add(pointerId);
            } else if (owners != null) {
                owners.remove(pointerId);
                if (owners.isEmpty()) pointerOwners.remove(bit);
            }
        }

        int targetState = computeButtonState();
        int newlyReleased = buttonState & ~targetState;
        int newlyPressed = targetState & ~buttonState;
        int currentState = buttonState;

        // SDL Android derives the changed button from the complete state bitmask.
        // Keep transitions atomic so simultaneous FIRE/AIM edges cannot mask each other.
        for (int bit = 1; bit <= 8; bit <<= 1) {
            if ((newlyReleased & bit) != 0) {
                currentState &= ~bit;
                buttonState = currentState;
                listener.onTransition(currentState, false);
            }
        }
        for (int bit = 1; bit <= 8; bit <<= 1) {
            if ((newlyPressed & bit) != 0) {
                currentState |= bit;
                buttonState = currentState;
                listener.onTransition(currentState, true);
            }
        }
    }

    void releaseAll(TransitionListener listener) {
        if (listener == null) throw new IllegalArgumentException("TransitionListener is required.");
        int remaining = buttonState;
        for (int bit = 1; bit <= 8; bit <<= 1) {
            if ((remaining & bit) != 0) {
                remaining &= ~bit;
                buttonState = remaining;
                listener.onTransition(remaining, false);
            }
        }
        pointerOwners.clear();
        buttonState = 0;
    }

    private int computeButtonState() {
        int result = 0;
        for (Integer bit : pointerOwners.keySet()) result |= bit;
        return result;
    }
}
