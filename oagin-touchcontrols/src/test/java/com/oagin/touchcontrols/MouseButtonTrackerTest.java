package com.oagin.touchcontrols;

import org.junit.Test;

import java.util.ArrayList;
import java.util.List;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertTrue;

public final class MouseButtonTrackerTest {
    private static final class Edge {
        final int state;
        final boolean pressed;

        Edge(int state, boolean pressed) {
            this.state = state;
            this.pressed = pressed;
        }
    }

    private static MouseButtonTracker.TransitionListener record(List<Edge> edges) {
        return (state, pressed) -> edges.add(new Edge(state, pressed));
    }

    @Test
    public void fireTapEmitsDownThenUp() {
        MouseButtonTracker tracker = new MouseButtonTracker();
        List<Edge> edges = new ArrayList<>();
        tracker.setPointerButton(4, 1, true, record(edges));
        tracker.setPointerButton(4, 1, false, record(edges));

        assertEquals(2, edges.size());
        assertEquals(1, edges.get(0).state);
        assertTrue(edges.get(0).pressed);
        assertEquals(0, edges.get(1).state);
        assertTrue(!edges.get(1).pressed);
        assertEquals(0, tracker.getButtonState());
    }

    @Test
    public void fireAndAimStayIndependentAcrossPointers() {
        MouseButtonTracker tracker = new MouseButtonTracker();
        List<Edge> edges = new ArrayList<>();
        tracker.setPointerButton(1, 1, true, record(edges));
        tracker.setPointerButton(2, 2, true, record(edges));
        tracker.setPointerButton(2, 2, false, record(edges));
        tracker.setPointerButton(1, 1, false, record(edges));

        assertEquals(4, edges.size());
        assertEquals(1, edges.get(0).state);
        assertEquals(3, edges.get(1).state);
        assertEquals(1, edges.get(2).state);
        assertEquals(0, edges.get(3).state);
        assertTrue(edges.get(0).pressed);
        assertTrue(edges.get(1).pressed);
        assertTrue(!edges.get(2).pressed);
        assertTrue(!edges.get(3).pressed);
        assertEquals(0, tracker.getButtonState());
    }

    @Test
    public void sharedButtonStaysHeldUntilItsLastPointerReleases() {
        MouseButtonTracker tracker = new MouseButtonTracker();
        List<Edge> edges = new ArrayList<>();
        tracker.setPointerButton(5, 1, true, record(edges));
        tracker.setPointerButton(6, 1, true, record(edges));
        tracker.setPointerButton(5, 1, false, record(edges));
        assertEquals(1, tracker.getButtonState());
        assertEquals(1, edges.size());

        tracker.setPointerButton(6, 1, false, record(edges));
        assertEquals(0, tracker.getButtonState());
        assertEquals(2, edges.size());
    }

    @Test
    public void duplicateDownAndUnownedUpDoNotCreateExtraEdges() {
        MouseButtonTracker tracker = new MouseButtonTracker();
        List<Edge> edges = new ArrayList<>();
        tracker.setPointerButton(9, 1, true, record(edges));
        tracker.setPointerButton(9, 1, true, record(edges));
        tracker.setPointerButton(8, 1, false, record(edges));
        assertEquals(1, edges.size());
        assertEquals(1, tracker.getButtonState());
    }

    @Test
    public void releaseAllReleasesEveryHeldButton() {
        MouseButtonTracker tracker = new MouseButtonTracker();
        List<Edge> edges = new ArrayList<>();
        tracker.setPointerButton(1, 1, true, record(edges));
        tracker.setPointerButton(2, 2, true, record(edges));
        tracker.releaseAll(record(edges));
        tracker.releaseAll(record(edges));

        assertEquals(4, edges.size());
        assertEquals(2, edges.get(2).state);
        assertTrue(!edges.get(2).pressed);
        assertEquals(0, edges.get(3).state);
        assertTrue(!edges.get(3).pressed);
        assertEquals(0, tracker.getButtonState());
    }
}
