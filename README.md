# Dangcorp: Danger Control & Response Platform

**"Simulation-First" MVP for Autonomous Home Safety**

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

We use a Behavior Tree (implemented with `py_trees`) to manage the robot's state.

**Tree Structure:**
*   **Root** (Selector)
    *   **Emergency Sequence** (Sequence)
        *   `CheckAnomaly` (Condition)
        *   `Consult_Gemini` (Action)
        *   `Execute_Containment` (Action)
    *   **Patrol Sequence** (Sequence)
        *   `Patrol Waypoints` (Action)
    *   **Idle** (Action)

**"Consult_Gemini" Leaf Explanation:**
When an anomaly is suspected (e.g., sensor threshold crossed), this leaf triggers. It performs the following steps:
1.  **Trigger**: Publishes a request to the `ReasoningAgent`.
2.  **Process**: The agent processes the latest image using Google Gemini 1.5 Flash API.
3.  **Result**: The behavior waits for the analysis result (`threat_detected`, `type`, `action`) on the blackboard.
4.  **Decision**: If a threat is confirmed, the sequence proceeds to containment; otherwise, it returns failure (resuming patrol).

## 3. The "Gemini Reasoning Node" (Code Skeleton)

See `dangcorp/reasoning_agent.py` for the complete implementation.

**Functionality:**
*   Subscribes to `/camera/image_raw` (updates internal state).
*   Subscribes to `/consult_gemini_trigger` to initiate analysis.
*   Sends images to Gemini 1.5 Flash API.
*   Publishes parsed actions to `/robot/command`.

**System Prompt:**
*"You are a safety robot. Analyze this image for [fire, weapon, gas, sparks]. Return ONLY JSON: `{'threat_detected': bool, 'type': str, 'action': str, 'confidence': float}`."*

## 4. The Simulation Environment Strategy

**Gazebo World (`house.sdf`):**
*   We use a custom `house.sdf` world featuring a simple home structure with walls, ground plane, and sun.
*   **Sensors**: The simulated `security_robot` is equipped with a differential drive base and a camera sensor (`/camera/image_raw`).
*   **Bridge**: We use `ros_gz_bridge` to connect Gazebo topics (camera, cmd_vel) to ROS 2.

**Visualizing Actions:**
*   **Hydro Spray (Fire):** Simulated by a particle emitter model (placeholder in SDF).
*   **Locking Doors:** Represented by visual changes in door models (color change).
*   **Gas Leak:** Represented by a semi-transparent green sphere (`gas_cloud`) which disappears upon containment.

## 5. The "SURGE" Pitch Narrative

**Scaling Safety, Minus the Hardware Headache.**

Traditional home security suffers from the "Cat Problem"—motion sensors trigger on pets, shadows, and curtains, leading to alarm fatigue and ignored threats. **Dangcorp** solves this by introducing **Semantic Security**. By integrating **Google Gemini 1.5 Flash**, our robots don't just "see" motion; they *understand* context, instantly distinguishing a harmless candle from a raging fire or a family member from an intruder. Our **Simulation-First** approach allows us to train and validate these complex decision-making loops across millions of procedurally generated home scenarios *before* we manufacture a single screw. This means we can deploy a battle-tested, AI-driven guardian that is infinitely scalable and fundamentally smarter than anything on the market today.
