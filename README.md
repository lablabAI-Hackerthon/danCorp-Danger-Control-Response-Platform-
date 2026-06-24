# Dangcorp: Danger Control & Response Platform

## 1. The Architecture & Tech Stack

*   **OS/Middleware:** Ubuntu 22.04 + ROS 2 Humble.
*   **Simulation:** Gazebo Fortress (Ignition) for physics (water spraying, gas clouds).
*   **Reasoning Engine:** Google Gemini 1.5 Flash API (for speed and JSON output).
*   **Node Structure:**
    *   `navigation_node` (Nav2 stack): Autonomous navigation.
    *   `perception_node` (Camera/Lidar data collection): Handles sensor input.
    *   `reasoning_node` (The Gemini Agent - Brain): Interfaces with Gemini 1.5 Flash.
    *   `action_controller` (Interface to simulated actuators): Executes physical containment actions.
    *   `cloud_reporter` (Handles Twilio/External API calls): Reports incidents to external authorities.

## 2. The Logic & Behavior Tree

We use a **Behavior Tree** (using `py_trees`) to manage the robot's state:

**States:** `Idle` -> `Patrol` -> `anomaly_detected` -> `Consult_Gemini` -> `Execute_Containment`.

**"Consult_Gemini" Leaf Workflow:**
1.  **Trigger:** When `anomaly_detected` is True (e.g., sensor threshold crossed).
2.  **Pause:** The robot pauses navigation.
3.  **Capture:** The robot captures the current image from `/camera/image_raw`.
4.  **Send:** The image is sent to the Gemini 1.5 Flash API.
5.  **Parse:** The returned JSON (`threat_detected`, `type`, `action`, `confidence`) is parsed.
6.  **Decision:** If `threat_detected` is True, the tree transitions to `Execute_Containment`.

## 3. The "Gemini Reasoning Node" (Code Skeleton)

The `reasoning_agent.py` node is the brain of the operation.

*   **Functionality:** Subscribes to `/camera/image_raw` and `/consult_gemini_trigger`. When triggered, it sends the latest image to the Gemini API.
*   **System Prompt:** *"You are a safety robot. Analyze this image for [fire, weapon, gas, sparks]. Return ONLY JSON: `{'threat_detected': bool, 'type': str, 'action': str, 'confidence': float}`."*
*   **Output:** Publishes the parsed action to `/robot/command`.

## 4. The Simulation Environment Strategy

**Gazebo World (`house.sdf`):**
*   We use a custom SDF world file defining a home environment with a robot model.
*   **Sensors:** Simulated RGB camera and Lidar.

**Visualizing Actions:**
*   **Hydro Spray (Fire):** Simulated by a particle emitter on the robot that activates when the "spray" action is received.
*   **Locking Doors:** Simulated by changing the visual appearance (color) of door models to RED and disabling their joints.
*   **Gas/Spark:** Represented by visual markers in the simulation that the robot can detect.

## 5. The "SURGE" Pitch Narrative

**Scaling Safety with "Simulation-First" Intelligence.**

Hardware is hard, but intelligence shouldn't be limited by it. **Dangcorp** is a **Simulation-First** autonomous home safety platform that leverages **Google Gemini 1.5 Flash** to bring **Semantic Security** to the edge. Unlike traditional systems that flood users with false alarms from shifting shadows or pets, Dangcorp *understands* the environment. By simulating millions of edge cases—from gas leaks to armed intruders—in a high-fidelity physics engine before deployment, we validate our AI's decision-making loop without risking a single physical prototype. This approach solves the "False Positive" plague of home security: our robot distinguishes a candle from a house fire, ensuring that when we alert the authorities, it's real. We are building the brain first, ensuring scalability and reliability from Day 1.
