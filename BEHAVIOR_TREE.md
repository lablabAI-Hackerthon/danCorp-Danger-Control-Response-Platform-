# Logic & Behavior Tree

The robot's high-level logic is managed by a Behavior Tree using `py_trees`.

## States

### 1. `Idle`
*   **Description:** The default state when no tasks are active. The robot waits for a start command or schedule.

### 2. `Patrol`
*   **Description:** The robot navigates through a set of predefined waypoints in the home.
*   **Implementation:** A sequence of navigation actions.

### 3. `anomaly_detected`
*   **Description:** Triggered by low-level sensors (e.g., motion detector, gas sensor threshold, or random probability in simulation).
*   **Outcome:** Transitions the tree to the consultation phase.

### 4. `Consult_Gemini` (Leaf Node)
*   **Workflow:**
    1.  **Pause:** Stop the robot (`cmd_vel` = 0).
    2.  **Capture:** Grab the current frame from `/camera/image_raw`.
    3.  **Send:** Transmit image to Gemini 1.5 Flash API.
    4.  **Parse:** Receive and validate the JSON response.
    5.  **Decide:** Update the blackboard with the result (`threat_detected`, `action`).

### 5. `Execute_Containment`
*   **Description:** Executes the physical response if a threat is confirmed.
*   **Actions:**
    *   Publish to `/robot/command` to trigger the `action_controller`.
    *   Example: Turn on water spray particle emitter.

## Tree Structure

```
Root (Selector)
|
+-- Emergency Sequence (Sequence)
|   |
|   +-- Check Anomaly (Condition)
|   +-- Consult Gemini (Action)
|   +-- Execute Containment (Action)
|
+-- Patrol Sequence (Sequence)
|   |
|   +-- Patrol Waypoints (Action)
|
+-- Idle (Action)
```
