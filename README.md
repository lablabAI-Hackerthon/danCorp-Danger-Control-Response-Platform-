# Dangcorp: Danger Control & Response Platform

This project is a "Simulation-First" MVP for an autonomous home safety robot. It leverages ROS 2 Humble, Gazebo Fortress (Ignition), and Google Gemini 1.5 Flash for high-level semantic reasoning.

## 1. The Architecture & Tech Stack

*   **OS/Middleware:** Ubuntu 22.04 + ROS 2 Humble.
*   **Simulation:** Gazebo Fortress (Ignition) for physics and visual simulation (water spraying, gas clouds).
*   **Reasoning Engine:** Google Gemini 1.5 Flash API (for fast JSON output and semantic understanding).
*   **Node Structure:**
    *   `navigation_node` (Nav2 stack): Responsible for moving the robot around the house, patrolling waypoints, and avoiding obstacles.
    *   `perception_node` (Camera/Lidar): Collects sensor data. In this MVP, it primarily handles the camera feed (`/camera/image_raw`) for visual analysis.
    *   `reasoning_node` (Gemini Agent): The "Brain". It subscribes to image data and, when triggered, sends frames to Gemini to determine if a threat exists (Fire, Weapon, Gas, Electrical Fault).
    *   `action_controller`: Interface to simulated actuators (e.g., locking doors, spraying water). It receives commands from the reasoning node.
    *   `cloud_reporter`: Handles external API calls (e.g., Twilio for SMS alerts) to notify authorities or the homeowner.

## 2. The Logic & Behavior Tree

The robot's high-level state is managed by a Behavior Tree (using `py_trees`). The tree is structured as a priority selector:

1.  **Emergency Sequence:** Highest priority.
    *   **Condition:** `Anomaly Detected?` (Checks sensors or a manual trigger).
    *   **Action:** `Consult_Gemini` (Pauses robot, sends image to LLM, parses JSON decision).
    *   **Action:** `Execute_Containment` (Performs the action returned by Gemini, e.g., "Spray Water").
2.  **Patrol Sequence:**
    *   **Action:** `Patrol` (Move between waypoints).
3.  **Idle:** Fallback state.

**"Consult_Gemini" Leaf:**
This leaf node triggers the `reasoning_node` via a ROS topic (`/gemini/trigger`). It then waits for a result on `/robot/command`. The node pauses the robot to ensure a stable image is captured and analyzed.

## 3. The "Gemini Reasoning Node"

See `dangcorp/reasoning_agent.py` for the implementation.

**Functionality:**
*   Subscribes to `/camera/image_raw`.
*   Subscribes to `/gemini/trigger`.
*   When triggered, it takes the latest image and sends it to the Gemini 1.5 Flash API.
*   **System Prompt:** *"You are a safety robot. Analyze this image for [fire, weapon, gas, sparks]. Return ONLY JSON: `{'threat_detected': bool, 'type': str, 'action': str, 'confidence': float}`."*
*   Publishes the parsed action to `/robot/command`.

## 4. The Simulation Environment Strategy

The simulation is built in Gazebo Fortress using `house.sdf`.

**Setup:**
*   A basic house layout with walls and rooms.
*   **Visual cues for actions:**
    *   **Fire:** Represented by a red emissive sphere or particle emitter.
    *   **Gas:** Represented by a semi-transparent green sphere/cloud.
    *   **Water Spray:** Simulated by a particle emitter attached to the robot or a visual marker appearing near the fire.
    *   **Locked Door:** A visual change in the door model (e.g., turning red) indicates the "Locked" state.

**Action Phase:**
When the robot decides to "Spray Water", it publishes a message that triggers a plugin or a simple visual marker in Gazebo to represent the water stream. For the MVP, we log the action and can toggle a visual marker's visibility.

## 5. The "SURGE" Pitch Narrative

**"Simulation-First Security: Scaling Safely with Semantic Intelligence."**

Traditional home security systems are plagued by false positives—a flickering candle triggers a fire alarm, or a pet triggers a motion sensor. Hardware prototypes are expensive and slow to iterate. **Dangcorp** solves this by adopting a **Simulation-First** approach, allowing us to test thousands of dangerous scenarios (fire, armed intruders, gas leaks) safely in a virtual environment without risking physical assets. By integrating **Google Gemini 1.5 Flash**, we move beyond simple motion detection to **Semantic Security**: our robot understands *context*. It can distinguish a cooking fire from an uncontrolled blaze, or a family member from an armed intruder. This MVP demonstrates a scalable, intelligent, and cost-effective solution that is ready to deploy to millions of homes, starting in the cloud.
