### 1. The Architecture & Tech Stack

*   **OS/Middleware:** Ubuntu 22.04 + ROS 2 Humble.
*   **Simulation:** Gazebo Fortress (Ignition) for physics (water spraying, gas clouds).
*   **Reasoning Engine:** Google Gemini 1.5 Flash API (for speed and JSON output).
*   **Node Structure:**
    *   `navigation_node` (Nav2 stack): Handles autonomous patrol and path planning.
    *   `perception_node` (Camera/Lidar data collection): Publishes sensor data to topics.
    *   `reasoning_node` (The Gemini Agent - Brain): Interfaces with Gemini to provide context and decision-making capabilities based on sensory input.
    *   `action_controller` (Interface to simulated actuators): Executes physical mitigation actions (e.g., spraying, locking).
    *   `cloud_reporter` (Handles Twilio/External API calls): Automates alerting to external authorities or owners.

### 2. The Logic & Behavior Tree

We utilize a state-managing Behavior Tree composed using `py_trees`:

*   **States:** `Idle`  `Patrol`  `anomaly_detected`  `Consult_Gemini`  `Execute_Containment`.
*   **"Consult_Gemini" Leaf Explanation:** When an anomaly is suspected, the robot's movement is paused. The node captures a frame from `/camera/image_raw` and forwards it to the Gemini 1.5 Flash API along with a system prompt. It waits for Gemini's structured JSON response to determine if a genuine threat exists, writing the result to the Behavior Tree blackboard.

### 3. The "Gemini Reasoning Node" (Code Skeleton)

The node is implemented in `reasoning_agent.py`. It subscribes to `/camera/image_raw`. Upon visual trigger, the image is passed to the Gemini 1.5 Flash API.
*   **System Prompt:** *"You are a safety robot. Analyze this image for [fire, weapon, gas, sparks]. Return ONLY JSON: `{'threat_detected': bool, 'type': str, 'action': str, 'confidence': float}`."*
*   **Output:** Generates JSON payload on `/robot/command`.

### 4. The Simulation Environment Strategy

*   **Gazebo World Setup (`house.sdf`):** We use a home environment (`house.sdf`) containing a `security_robot` equipped with a simulated camera sensor and a differential drive mechanism.
*   **Action Simulation:** "Actions" are handled visually for demo purposes. For example, "Hydro Spray" triggers a particle emitter attached to the robot. "Locking" changes the targeted door frame to red to signal locked status.

### 5. The "SURGE" Pitch Narrative

**Scaling Safety, Minus the Hardware Headache.**

Traditional home security suffers from the "Cat Problem"—motion sensors trigger on pets, shadows, and curtains, leading to alarm fatigue and ignored threats. **Dangcorp** solves this by introducing **Semantic Security**. By integrating **Google Gemini 1.5 Flash**, our robots don't just "see" motion; they *understand* context, instantly distinguishing a harmless candle from a raging fire or a family member from an intruder. Our **Simulation-First** approach allows us to train and validate these complex decision-making loops across millions of procedurally generated home scenarios *before* we manufacture a single screw. This means we can deploy a battle-tested, AI-driven guardian that is infinitely scalable and fundamentally smarter than anything on the market today.
