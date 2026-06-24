### The Logic & Behavior Tree

* Outline a Behavior Tree (using `py_trees`) that manages the state: `Idle` -> `Patrol` -> `anomaly_detected` -> `Consult_Gemini` -> `Execute_Containment`.
* **"Consult_Gemini" Leaf Explanation:**
  When an anomaly is suspected (e.g., motion detected, sensor threshold crossed), this leaf triggers. It performs the following steps:
  1. **Pause**: Stops the robot's movement.
  2. **Capture**: Takes a snapshot from the `/camera/image_raw` topic.
  3. **Send**: Transmits the image to the Google Gemini 1.5 Flash API with a specific system prompt.
  4. **Parse**: Waits for the JSON response containing the threat assessment.
  5. **Update Blackboard**: Writes the result (`threat_detected`, `type`, `action`) to the Behavior Tree blackboard for subsequent nodes to use.