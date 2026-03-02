### 2. The Logic & Behavior Tree

We use a Behavior Tree (implemented with `py_trees`) to manage the robot's state:
`Idle` -> `Patrol` -> `anomaly_detected` -> `Consult_Gemini` -> `Execute_Containment`.

*   **Root** (Selector)
    *   **Emergency Sequence** (Sequence)
        *   `Anomaly Detected?` (Condition)
        *   `Consult_Gemini` (Action)
        *   `Threat Confirmed?` (Condition)
        *   `Execute_Containment` (Action)
    *   **Patrol Sequence** (Sequence)
        *   `Is Battery Low?` (Condition - Inverted)
        *   `Patrol Waypoints` (Action)
    *   **Idle** (Action)

**"Consult_Gemini" Leaf Explanation:**
When an anomaly is suspected (e.g., motion detected, sensor threshold crossed), this leaf triggers. It performs the following steps:
1.  **Pause**: Stops the robot's movement.
2.  **Capture**: Takes a snapshot from the `/camera/image_raw` topic.
3.  **Send**: Transmits the image to the Google Gemini 1.5 Flash API with a specific system prompt.
4.  **Parse**: Waits for the JSON response containing the threat assessment.
5.  **Update Blackboard**: Writes the result (`threat_detected`, `type`, `action`) to the Behavior Tree blackboard for subsequent nodes to use.
