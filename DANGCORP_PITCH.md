# Dangcorp: Danger Control & Response Platform

## 1. The Architecture & Tech Stack

*   **OS/Middleware:** Ubuntu 22.04 + ROS 2 Humble.
*   **Simulation:** Gazebo Fortress (Ignition) for physics (water spraying, gas clouds).
*   **Reasoning Engine:** Google Gemini 1.5 Flash API (for speed and JSON output).
*   **Node Structure:**
    *   `navigation_node` (Nav2 stack): Handles autonomous patrol and path planning.
    *   `perception_node` (Camera/Lidar data collection): Publishes sensor data to topics.
    *   `reasoning_node` (The Gemini Agent - Brain): The core logic unit that interfaces with Gemini.
    *   `action_controller` (Interface to simulated actuators): Executes physical actions like locking doors or spraying water.
    *   `cloud_reporter` (Handles Twilio/External API calls): Sends alerts to authorities or owners.

## 2. The Logic & Behavior Tree

We use a Behavior Tree (implemented with `py_trees`) to manage the robot's state: `Idle` -> `Patrol` -> `anomaly_detected` -> `Consult_Gemini` -> `Execute_Containment`.

**Tree Structure:**
*   **Root** (Selector)
    *   **Emergency Sequence** (Sequence)
        *   `CheckAnomaly` (Condition): Detects potential threats via sensors.
        *   `ConsultGemini` (Action): Pauses the robot, captures an image, sends it to the LLM, and waits for a decision.
        *   `ExecuteContainment` (Action): Executes physical containment based on the decision and resets the anomaly trigger.
    *   **Patrol Sequence** (Sequence)
        *   `Patrol Waypoints` (Action)
    *   **Idle** (Action)

**"Consult_Gemini" Leaf Explanation:**
When an anomaly is suspected, this leaf triggers. It performs the following steps:
1.  **Pause**: Stops the robot's movement.
2.  **Capture**: Takes a snapshot from the `/camera/image_raw` topic.
3.  **Send**: Transmits the image to the Google Gemini 1.5 Flash API with a specific system prompt.
4.  **Parse**: Waits for the JSON response containing the threat assessment.
5.  **Update Blackboard**: Writes the result to the Behavior Tree blackboard for subsequent nodes to use.

## 3. The "Gemini Reasoning Node" (Code Skeleton)

See `dangcorp/reasoning_agent.py` for the complete implementation.

**Functionality:**
*   Subscribes to `/camera/image_raw` and `/consult_gemini_trigger`.
*   Sends images to Gemini 1.5 Flash API using a background thread when triggered.
*   Publishes parsed actions to `/robot/command`.

**System Prompt:**
*"You are a safety robot. Analyze this image for [fire, weapon, gas, sparks]. Return ONLY JSON: `{'threat_detected': bool, 'type': str, 'action': str, 'confidence': float}`."*

## 4. The Simulation Environment Strategy

**Gazebo World (`house.sdf`):**
*   We use a standard home environment with a custom `security_robot` model (blue box chassis) equipped with a camera sensor and two wheels for differential drive.

**Visualizing Actions:**
*   **Hydro Spray (Fire):** We use a particle emitter attached to the robot's end-effector. When the "Hydro Spray" action is triggered, we publish a message to enable the emitter, creating a visual spray effect.
*   **Locking Doors:** Doors are models with a visual plugin. When the "Lock" command is received, the plugin changes the door frame's color to **Red** and sets the joint velocity limit to 0 (effectively locking it).
*   **Gas Leak:** A visual "green cloud" model represents gas. When the valve is closed, this model is hidden or scaled down to zero.

## 5. The "SURGE" Pitch Narrative

**Scaling Safety, Minus the Hardware Headache.**

Traditional home security suffers from the "Cat Problem"—motion sensors trigger on pets, shadows, and curtains, leading to alarm fatigue and ignored threats. **Dangcorp** solves this by introducing **Semantic Security**. By integrating **Google Gemini 1.5 Flash**, our robots don't just "see" motion; they *understand* context, instantly distinguishing a harmless candle from a raging fire or a family member from an intruder. Our **Simulation-First** approach allows us to train and validate these complex decision-making loops across millions of procedurally generated home scenarios *before* we manufacture a single screw. This means we can deploy a battle-tested, AI-driven guardian that is infinitely scalable and fundamentally smarter than anything on the market today.
