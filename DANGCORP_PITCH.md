# Dangcorp: Danger Control & Response Platform

## 1. The Architecture & Tech Stack

* **OS/Middleware:** Ubuntu 22.04 + ROS 2 Humble.
* **Simulation:** Gazebo Fortress (Ignition) for physics (water spraying, gas clouds).
* **Reasoning Engine:** Google Gemini 1.5 Flash API (for speed and JSON output).
* **Node Structure:**
  * `navigation_node` (Nav2 stack): Handles autonomous patrol and path planning.
  * `perception_node` (Camera/Lidar data collection): Publishes sensor data to topics.
  * `reasoning_node` (The Gemini Agent - Brain): Interfaces with the Gemini 1.5 Flash API to analyze imagery and determine threats.
  * `action_controller` (Interface to simulated actuators): Receives commands and triggers Gazebo plugins (particle emitters, color changes) to simulate physical containment.
  * `cloud_reporter` (Handles Twilio/External API calls): Transmits structured alerts to external authorities or owners based on verified threats.

## 2. The Logic & Behavior Tree

The system is orchestrated by a `py_trees` Behavior Tree that runs on a 1.0 Hz tick cycle, transitioning smoothly between routine tasks and emergency responses.

*   **Tree Structure:**
    *   **Root** (Selector)
        *   **Emergency Sequence** (Sequence)
            *   `anomaly_detected` (Condition)
            *   `Consult_Gemini` (Action)
            *   `Threat Confirmed?` (Condition)
            *   `Execute_Containment` (Action)
        *   **Patrol Sequence** (Sequence)
            *   `Patrol Waypoints` (Action)
        *   **Idle** (Action)

*   **"Consult_Gemini" Leaf:**
    When the `anomaly_detected` node triggers, execution moves to the `Consult_Gemini` leaf. This action handles the asynchronous communication with the LLM:
    1.  **Pause**: Commands the robot to hold its current position.
    2.  **Capture**: Requests a frame from the `/camera/image_raw` topic.
    3.  **Send**: Pushes the image to the Gemini 1.5 Flash API along with the strict system prompt for JSON generation.
    4.  **Parse & Wait**: The node returns a `RUNNING` status while it waits for the API callback. Once the JSON decision is parsed and published to `/robot/command`, it writes the results to the Behavior Tree blackboard.

## 3. The "Gemini Reasoning Node" (Code Skeleton)

Code provided in `dangcorp/reasoning_agent.py`. The node correctly uses the exact system prompt: "You are a safety robot. Analyze this image for [fire, weapon, gas, sparks]. Return ONLY JSON: {'threat_detected': bool, 'type': str, 'action': str, 'confidence': float}."

## 4. The Simulation Environment Strategy

The physical consequences of the system's decisions are simulated in a realistic `house.sdf` Gazebo Fortress world.

*   **Setup:** We utilize a procedurally generated residential map, heavily populating it with mock sensors (e.g., thermal bounds for fire, proximity checks against invisible "gas leak" collision volumes). The robot navigates via Nav2 and streams visual data from an attached RGB-D camera sensor.
*   **Action Visualizations:**
    *   **Hydro Spray (Fire):** When Gemini outputs `{'action': 'spray'}`, the `action_controller` node sends a message to an Ignition plugin attached to the robot's end-effector. This toggles a particle emitter, spraying blue/white particles over the affected mesh.
    *   **Lock Doors (Intruder):** Upon receiving `{'action': 'lock'}`, the visual plugin targeting the home's door models executes a color shift to vivid **Red** and immediately forces the joint velocity limit to 0, physically preventing traversal in the simulation.
    *   **Close Valve (Gas Leak):** A localized green cloud particle effect simulating the leak is dynamically scaled to zero to visually verify the containment action.

## 5. The "SURGE" Pitch Narrative

**Scaling Safety, Minus the Hardware Headache.**

Traditional home security suffers from the "Cat Problem"—motion sensors trigger on pets, shadows, and curtains, leading to alarm fatigue and ignored threats. **Dangcorp** solves this by introducing **Semantic Security**. By integrating **Google Gemini 1.5 Flash**, our robots don't just "see" motion; they *understand* context, instantly distinguishing a harmless candle from a raging house fire or a family member from an armed intruder. Our **Simulation-First** approach allows us to train and validate these complex decision-making loops across millions of procedurally generated home scenarios *before* we manufacture a single screw. This means we can deploy a battle-tested, AI-driven guardian that is infinitely scalable, dramatically cheaper to iterate on, and fundamentally smarter than anything on the market today.
