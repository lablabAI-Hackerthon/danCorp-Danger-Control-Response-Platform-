# Dangcorp: Danger Control & Response Platform

**"Simulation-First" MVP for Autonomous Home Safety**

## 1. The Architecture & Tech Stack

*   **OS/Middleware:** Ubuntu 22.04 + ROS 2 Humble.
*   **Simulation:** Gazebo Fortress (Ignition) for physics and visual simulation.
*   **Reasoning Engine:** Google Gemini 1.5 Flash API (for speed and JSON output).
*   **Node Structure:**
    *   `navigation_node`: Handles autonomous patrol and path planning (Simulated in MVP via Behavior Tree).
    *   `perception_node`: Simulated via Gazebo Sensors Plugin (Camera).
    *   `reasoning_agent` (The Gemini Agent - Brain): The core logic unit that interfaces with Gemini upon trigger.
    *   `behavior_tree_node`: Manages the robot's state using `py_trees`.
    *   `action_controller`: Interface to simulated actuators (logs actions).
    *   `cloud_reporter`: Handles external API calls (logs alerts).

## 2. The Logic & Behavior Tree

We use a Behavior Tree (implemented with `py_trees`) to manage the robot's state.

**Tree Structure:**
*   **Root** (Selector)
    *   **Emergency Sequence** (Sequence)
        *   `Check Anomaly` (Condition: Checks `/anomaly/trigger` or sensor threshold)
        *   `Consult Gemini` (Action: Triggers Gemini analysis)
        *   `Execute Containment` (Action: Performs physical response)
    *   **Patrol Sequence** (Sequence)
        *   `Patrol Waypoints` (Action: Simulated patrol loop)

**"Consult Gemini" Behavior:**
When an anomaly is suspected, this leaf triggers:
1.  **Trigger**: Publishes to `/gemini/trigger`.
2.  **Process**: The `reasoning_agent` captures the latest image from `/camera/image_raw` and sends it to Gemini 1.5 Flash.
3.  **Parse**: Waits for the JSON response on `/robot/command`.
4.  **Decide**: If `threat_detected` is True, returns SUCCESS. Else, returns FAILURE (false positive) and resumes patrol.

## 3. The "Gemini Reasoning Node" (Code Skeleton)

See `dangcorp/reasoning_agent.py` for the complete implementation.

**Functionality:**
*   Subscribes to `/camera/image_raw` (caches latest frame).
*   Subscribes to `/gemini/trigger`.
*   Sends images to Gemini 1.5 Flash API only when triggered.
*   Publishes parsed actions to `/robot/command`.

**System Prompt:**
*"You are a safety robot. Analyze this image for [fire, weapon, gas, sparks]. Return ONLY JSON: `{'threat_detected': bool, 'type': str, 'action': str, 'confidence': float}`."*

## 4. The Simulation Environment Strategy

**Gazebo World (`house.sdf`):**
*   **Environment**: A simple house structure with a simulated "Fire" source (red sphere) and "Gas Cloud" (green sphere).
*   **Sensors**: A static camera sensor is placed in the scene to simulate the robot's view, publishing to `/camera/image_raw`.
*   **Bridge**: `ros_gz_bridge` connects Ignition topics to ROS 2.

**Visualizing Actions (MVP):**
*   **Hydro Spray (Fire):** Simulated by logging "Activating Hydro Spray" in the `action_controller`.
*   **Locking Doors:** Simulated by logging "Locking all doors".
*   **Gas Leak:** Simulated by logging "Close Valve".

## 5. The "SURGE" Pitch Narrative

**Scaling Safety, Minus the Hardware Headache.**

Traditional home security suffers from the "Cat Problem"—motion sensors trigger on pets, shadows, and curtains, leading to alarm fatigue and ignored threats. **Dangcorp** solves this by introducing **Semantic Security**. By integrating **Google Gemini 1.5 Flash**, our robots don't just "see" motion; they *understand* context, instantly distinguishing a harmless candle from a raging fire or a family member from an intruder. Our **Simulation-First** approach allows us to train and validate these complex decision-making loops across millions of procedurally generated home scenarios *before* we manufacture a single screw. This means we can deploy a battle-tested, AI-driven guardian that is infinitely scalable and fundamentally smarter than anything on the market today.

---

## Running the Simulation

1.  **Prerequisites**: ROS 2 Humble, Gazebo Fortress, `ros_gz_bridge`, `google-generativeai`, `py_trees`.
2.  **Build**:
    ```bash
    colcon build --packages-select dangcorp
    source install/setup.bash
    ```
3.  **Set API Key**:
    ```bash
    export GOOGLE_API_KEY="your_api_key_here"
    ```
4.  **Launch**:
    ```bash
    ros2 launch dangcorp dangcorp_launch.py
    ```
5.  **Trigger Anomaly (Test)**:
    ```bash
    ros2 topic pub /anomaly/trigger std_msgs/msg/Empty "{}" --once
    ```
