# Dangcorp: Danger Control & Response Platform

## 1. The Architecture & Tech Stack

* **OS/Middleware:** Ubuntu 22.04 + ROS 2 Humble.
* **Simulation:** Gazebo Fortress (Ignition) for physics (water spraying, gas clouds).
* **Reasoning Engine:** Google Gemini 1.5 Flash API (for speed and JSON output).
* **Node Structure:**
  * `navigation_node` (Nav2 stack): Handles autonomous patrol and path planning across the simulated home.
  * `perception_node` (Camera/Lidar data collection): Gathers raw sensor data and streams RGB images.
  * `reasoning_node` (The Gemini Agent - Brain): Interfaces with the Gemini 1.5 Flash API to analyze imagery contextually and determine threats.
  * `action_controller` (Interface to simulated actuators): Receives commands and triggers Gazebo plugins (particle emitters, color changes) to simulate physical containment.
  * `cloud_reporter` (Handles Twilio/External API calls): Transmits structured alerts to external authorities or owners based on verified threats using URL-encoded POST requests.

## 2. The Logic & Behavior Tree

The system is orchestrated by a `py_trees` Behavior Tree transitioning smoothly between routine tasks and emergency responses.

*   **Tree Structure:**
    *   **Root** (Selector)
        *   **Emergency Sequence** (Sequence)
            *   `anomaly_detected` (Condition)
            *   `Consult_Gemini` (Action)
            *   `Execute_Containment` (Action)
        *   **Patrol Sequence** (Sequence)
            *   `Patrol Waypoints` (Action)
        *   **Idle** (Action)

*   **"Consult_Gemini" Leaf:**
    When the `anomaly_detected` node triggers, execution moves to the `Consult_Gemini` leaf. This custom `py_trees.behaviour.Behaviour`:
    1.  **Pause**: Commands the robot to hold its current position.
    2.  **Trigger Capture**: Publishes a `True` value to the `/reasoning_trigger` topic.
    3.  **Wait**: Returns `RUNNING` status while it waits asynchronously for the Reasoning Agent to process the frame using a background `ThreadPoolExecutor`.
    4.  **Parse & Act**: Once the JSON decision is parsed and published back to `/robot/command`, the `ConsultGemini` leaf writes the results to the Behavior Tree blackboard, unsets necessary locks, and returns `SUCCESS` to trigger `Execute_Containment`.

## 3. The "Gemini Reasoning Node" (Code Skeleton)

The implementation code is located in `dangcorp/reasoning_agent.py` and `dangcorp/behavior_tree_node.py`. The node strictly requires the `GOOGLE_API_KEY` environment variable.

**Functionality:** It subscribes to `/camera/image_raw` and `/reasoning_trigger`. When triggered, it uses a background executor to securely send the image to the Gemini 1.5 Flash API, preventing the main ROS 2 thread from blocking.

**System Prompt:**
*"You are a safety robot. Analyze this image for [fire, weapon, gas, sparks]. Return ONLY JSON: `{'threat_detected': bool, 'type': str, 'action': str, 'confidence': float}`."*

**Output:** The node parses the response and publishes the action to the `/robot/command` topic.

## 4. The Simulation Environment Strategy

The physical consequences of the system's decisions are simulated in a realistic `house.sdf` Gazebo Fortress world.

*   **Setup:** We utilize a standard home environment modified for our specific scenarios. The robot is equipped with a simulated RGB camera, LiDAR, and generic sensors for detection.
*   **Action Visualizations:**
    *   **Hydro Spray (Fire):** When Gemini outputs `{'action': 'spray'}`, the `action_controller` node sends a message to an Ignition plugin attached to the robot's end-effector. This toggles a particle emitter, spraying blue/white particles.
    *   **Lock Doors (Intruder):** Upon receiving `{'action': 'lock'}`, the visual plugin targeting the home's door models executes a color shift to vivid **Red** and forces the joint velocity limit to 0, physically preventing traversal.
    *   **Close Valve (Gas Leak):** A localized green cloud particle effect simulating the leak is dynamically scaled to zero to visually verify the containment action.

## 5. The "SURGE" Pitch Narrative

**Scaling Safety, Minus the Hardware Headache.**

Traditional home security suffers from the "Cat Problem"—motion sensors trigger on pets, shadows, and curtains, leading to alarm fatigue and ignored threats. **Dangcorp** solves this by introducing **Semantic Security**. By integrating **Google Gemini 1.5 Flash**, our robots don't just "see" motion; they *understand* context, instantly distinguishing a harmless candle from a raging house fire or a family member from an armed intruder. Our **Simulation-First** approach allows us to train and validate these complex decision-making loops across millions of procedurally generated home scenarios *before* we manufacture a single screw. This means we can deploy a battle-tested, AI-driven guardian that is infinitely scalable, dramatically cheaper to iterate on, and fundamentally smarter than anything on the market today.
