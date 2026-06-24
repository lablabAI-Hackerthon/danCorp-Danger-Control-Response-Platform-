# Dangcorp MVP Architecture

## Tech Stack
* **OS/Middleware:** Ubuntu 22.04 + ROS 2 Humble.
* **Simulation:** Gazebo Fortress (Ignition) for physics (water spraying, gas clouds).
* **Reasoning Engine:** Google Gemini 1.5 Flash API (for speed and JSON output).

## Node Structure
* `navigation_node` (Nav2 stack): Handles robot movement and path planning.
* `perception_node` (Camera/Lidar data collection): Collects sensor data and publishes to `/camera/image_raw`.
* `reasoning_node` (The Gemini Agent - Brain): Subscribes to `/camera/image_raw` and `/gemini/trigger`. Sends images to Gemini API and publishes decisions to `/robot/command`.
* `action_controller` (Interface to simulated actuators): Subscribes to `/robot/command` and executes simulated actions (e.g., locking doors, spraying water).
* `cloud_reporter` (Handles Twilio/External API calls): Subscribes to `/robot/command` and sends alerts to external APIs.

## Logic & Behavior Tree
The system uses a Behavior Tree (implemented with `py_trees`) to manage the robot's state:

1. **Root (Selector)**
    * **Emergency Sequence (Sequence)**
        * **Anomaly Detected? (Condition)**: Checks for simulated anomalies.
        * **Consult_Gemini (Action)**: Pauses the robot, triggers the reasoning node, and waits for a decision.
        * **Execute_Containment (Action)**: Executes the action commanded by the reasoning node.
    * **Patrol Sequence (Sequence)**
        * **Patrol (Action)**: Moves the robot through waypoints.
    * **Idle (Action)**: Default state when not patrolling or handling emergencies.

### "Consult_Gemini" Leaf
This leaf node triggers the `reasoning_node`. It sends a signal to capture the current camera image, send it to the Gemini 1.5 Flash LLM with a specific system prompt, and parse the JSON response. If a threat is detected, the tree transitions to the containment phase.
