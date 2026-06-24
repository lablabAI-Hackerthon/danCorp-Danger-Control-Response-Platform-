# Logic & Behavior Tree

The robot's decision-making process is managed by a Behavior Tree (BT) implemented using the `py_trees` library. The tree prioritizes emergency responses over routine patrols.

## Behavior Tree Structure

The root of the tree is a **Selector**, ensuring that the robot executes the highest-priority sequence available.

*   **Root** (Selector)
    *   **Emergency Sequence** (Sequence)
        *   **Condition:** `CheckAnomaly` (Detects sensor spikes or visual triggers)
        *   **Action:** `Consult_Gemini` (Analyzes the situation)
        *   **Action:** `Execute_Containment` (Performs safety actions)
    *   **Patrol Sequence** (Sequence)
        *   **Action:** `Patrol_Waypoints` (Navigates through the home)
    *   **Idle** (Fallback State)

## "Consult_Gemini" Leaf Logic

This action node is the bridge between the robot's physical state and the cloud-based reasoning engine.

1.  **Trigger:** When the `CheckAnomaly` condition returns `SUCCESS`, the `Consult_Gemini` node is ticked.
2.  **Pause:** The node immediately sends a `stop` command to the robot to ensure a stable image capture.
3.  **Capture:** It captures the latest frame from the `/camera/image_raw` topic.
4.  **Send:** The image is sent to the Google Gemini 1.5 Flash API with the system prompt: *"You are a safety robot. Analyze this image for [fire, weapon, gas, sparks]..."*
5.  **Wait:** The node returns `RUNNING` while waiting for the API response.
6.  **Parse:** Upon receiving the JSON response:
    *   If `threat_detected` is `True`, the node publishes the action to `/robot/command` and returns `SUCCESS`.
    *   If `threat_detected` is `False`, it returns `FAILURE` (allowing the tree to potentially resume patrol or re-check).
