# Dangcorp: Danger Control & Response Platform

**"Simulation-First" MVP for Autonomous Home Safety**

## 1. The Architecture & Tech Stack

*   **OS/Middleware:** Ubuntu 22.04 + ROS 2 Humble.
*   **Simulation:** Gazebo Fortress (Ignition) for physics (water spraying, gas clouds).
*   **Reasoning Engine:** Google Gemini 1.5 Flash API (for speed and JSON output).
*   **Node Structure:**
    *   `navigation_node` (Nav2 stack): Handles autonomous patrol and path planning.
    *   `perception_node` (Camera/Lidar data collection): Publishes sensor data to topics.
    *   `reasoning_node` (The Gemini Agent - Brain): The core logic unit that interfaces with Gemini. It subscribes to `/camera/image_raw` (storing the latest frame) and `/gemini/trigger` (to initiate analysis).
    *   `action_controller` (Interface to simulated actuators): Executes physical actions like locking doors or spraying water.
    *   `cloud_reporter` (Handles Twilio/External API calls): Sends alerts to authorities or owners.

## 2. The Logic & Behavior Tree

We use a Behavior Tree (implemented with `py_trees`) to manage the robot's state.

**Tree Structure:**
*   **Root** (Selector)
    *   **Emergency Flow** (Sequence, Memory=True)
        *   `AnomalyDetected?` (Condition): Checks for an anomaly trigger (e.g., via `/simulation/trigger_anomaly`).
        *   `Consult_Gemini` (Action): Pauses, sends a trigger to the Reasoning Agent, and waits for the analysis result.
        *   `Execute_Containment` (Action): Checks the analysis result and confirms if a containment action was executed.
    *   **Patrol Sequence** (Sequence, Memory=True)
        *   `Patrol Waypoints` (Action): Simulates patrol movement.
    *   **Idle** (Action): Fallback state.

**"Consult_Gemini" Leaf Explanation:**
When this leaf is ticked:
1.  **Trigger**: It publishes an empty message to `/gemini/trigger`.
2.  **Wait**: It returns `RUNNING` until a result is received from the Reasoning Agent on `/robot/command`.
3.  **Process**: Once the result arrives, it parses the JSON decision (Threat Detected, Type, Action) and updates the global Blackboard.
4.  **Complete**: It returns `SUCCESS`, allowing the tree to proceed to `Execute_Containment`.

## 3. The "Gemini Reasoning Node" (Code Skeleton)

See `dangcorp/reasoning_agent.py` for the complete implementation.

**Functionality:**
*   Subscribes to `/camera/image_raw` (updates internal buffer).
*   Subscribes to `/gemini/trigger`.
*   When triggered, sends the latest image to Gemini 1.5 Flash API.
*   Publishes parsed actions/analysis to `/robot/command`.

**System Prompt:**
*"You are a safety robot. Analyze this image for [fire, weapon, gas, sparks]. Return ONLY JSON: `{'threat_detected': bool, 'type': str, 'action': str, 'confidence': float}`."*

## 4. The Simulation Environment Strategy

**Gazebo World (`house.sdf`):**
*   We use a standard home environment with simulated hazards.
*   **Sensors**: The robot is equipped with a simulated RGB camera and LiDAR.

**Visualizing Actions:**
*   **Hydro Spray (Fire):** Simulated by a particle emitter triggered by the `ActionController`.
*   **Locking Doors:** Doors change color to **Red** and lock their joints.
*   **Gas Leak:** A visual "gas cloud" model is toggled based on valve status.

## 5. The "SURGE" Pitch Narrative

**Scaling Safety, Minus the Hardware Headache.**

Traditional home security suffers from the "Cat Problem"—motion sensors trigger on pets, shadows, and curtains, leading to alarm fatigue and ignored threats. **Dangcorp** solves this by introducing **Semantic Security**. By integrating **Google Gemini 1.5 Flash**, our robots don't just "see" motion; they *understand* context, instantly distinguishing a harmless candle from a raging fire or a family member from an intruder. Our **Simulation-First** approach allows us to train and validate these complex decision-making loops across millions of procedurally generated home scenarios *before* we manufacture a single screw. This means we can deploy a battle-tested, AI-driven guardian that is infinitely scalable and fundamentally smarter than anything on the market today.
