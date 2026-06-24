# Dangcorp: Danger Control & Response Platform

**"Simulation-First" MVP for Autonomous Home Safety**

## 1. The Architecture & Tech Stack

*   **OS/Middleware:** Ubuntu 22.04 + ROS 2 Humble.
*   **Simulation:** Gazebo Fortress (Ignition) for physics (water spraying, gas clouds).
*   **Reasoning Engine:** Google Gemini 1.5 Flash API (for speed and JSON output).
*   **Node Structure:**
    *   `navigation_node` (Nav2 stack): Handles autonomous patrol and path planning.
    *   `perception_node` (Camera/Lidar data collection): Publishes sensor data to topics.
    *   `reasoning_agent` (The Gemini Agent - Brain): The core logic unit that interfaces with Gemini. It subscribes to `/camera/image_raw` and `/consult_gemini_trigger`, and publishes JSON commands to `/robot/command`.
    *   `action_controller` (Interface to simulated actuators): Executes physical actions like locking doors or spraying water. It subscribes to `/robot/command`.
    *   `cloud_reporter` (Handles Twilio/External API calls): Sends alerts to authorities or owners. It subscribes to `/robot/command`.

## 2. The Logic & Behavior Tree

We use a Behavior Tree (implemented with `py_trees`) to manage the robot's state.

**Tree Structure:**
*   **Root** (Selector)
    *   **Emergency Sequence** (Sequence)
        *   `CheckAnomaly` (Condition): Checks for sensor triggers (simulated via `/mock_sensor_trigger`).
        *   `Consult_Gemini` (Action):
            1.  Publishes trigger to `reasoning_agent`.
            2.  Waits for result on `/robot/command`.
            3.  Updates blackboard with threat status.
        *   `Execute_Containment` (Action):
            1.  Checks if threat is confirmed.
            2.  Returns SUCCESS if handled (threat confirmed or false positive).
    *   **Patrol Sequence** (Sequence)
        *   `Patrol Waypoints` (Action): Moves the robot along a path (simulated).
    *   **Idle** (Action)

**"Consult_Gemini" Leaf Explanation:**
When an anomaly is suspected (e.g., motion detected, sensor threshold crossed), this leaf triggers. It performs the following steps:
1.  **Pause**: Stops the robot's movement (implicit in BT switching).
2.  **Trigger**: Publishes to `/consult_gemini_trigger`.
3.  **Process**: The `reasoning_agent` captures the latest image from `/camera/image_raw` and sends it to Gemini.
4.  **Parse**: The `reasoning_agent` publishes the parsed JSON decision to `/robot/command`.
5.  **Update Blackboard**: The BT node receives the command and updates `threat_confirmed`.

## 3. The "Gemini Reasoning Node" (Code Skeleton)

See `dangcorp/reasoning_agent.py` for the complete implementation.

**Functionality:**
*   Subscribes to `/camera/image_raw` and `/consult_gemini_trigger`.
*   Sends images to Gemini 1.5 Flash API.
*   Publishes parsed actions to `/robot/command`.

**System Prompt:**
*"You are a safety robot. Analyze this image for [fire, weapon, gas, sparks]. Return ONLY JSON: `{'threat_detected': bool, 'type': str, 'action': str, 'confidence': float}`."*

## 4. The Simulation Environment Strategy

**Gazebo World (`house.sdf`):**
*   We use a simple house environment with walls, a fire source, and a gas leak visualization.
*   **Robot**: A custom `security_robot` model equipped with a simulated RGB camera and differential drive plugin.
*   **Sensors**: The camera publishes to `/camera/image_raw`.

**Visualizing Actions:**
*   **Hydro Spray (Fire):** We use a particle emitter attached to the robot's end-effector. When the "Hydro Spray" action is triggered, we publish a message to enable the emitter, creating a visual spray effect.
*   **Locking Doors:** Doors are models with a visual plugin. When the "Lock" command is received, the plugin changes the door frame's color to **Red** and sets the joint velocity limit to 0 (effectively locking it).
*   **Gas Leak:** A visual "green cloud" model represents gas. When the valve is closed, this model is hidden or scaled down to zero.

## 5. The "SURGE" Pitch Narrative

**Scaling Safety, Minus the Hardware Headache.**

Traditional home security suffers from the "Cat Problem"—motion sensors trigger on pets, shadows, and curtains, leading to alarm fatigue and ignored threats. **Dangcorp** solves this by introducing **Semantic Security**. By integrating **Google Gemini 1.5 Flash**, our robots don't just "see" motion; they *understand* context, instantly distinguishing a harmless candle from a raging fire or a family member from an intruder. Our **Simulation-First** approach allows us to train and validate these complex decision-making loops across millions of procedurally generated home scenarios *before* we manufacture a single screw. This means we can deploy a battle-tested, AI-driven guardian that is infinitely scalable and fundamentally smarter than anything on the market today.
