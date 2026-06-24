# Dangcorp (Danger Control & Response Platform)

This repository contains the Simulation-First MVP for the Dangcorp autonomous home safety robot.

## 1. The Architecture & Tech Stack

*   **OS/Middleware:** Ubuntu 22.04 + ROS 2 Humble.
*   **Simulation:** Gazebo Fortress (Ignition) for physics (water spraying, gas clouds).
*   **Reasoning Engine:** Google Gemini 1.5 Flash API (for speed and JSON output).
*   **Node Structure:**
    *   `navigation_node` (Nav2 stack): Handles robot movement and path planning.
    *   `perception_node` (Camera/Lidar data collection): Collects sensor data.
    *   `reasoning_node` (The Gemini Agent - Brain): Analyzes images for threats using Gemini 1.5 Flash.
    *   `action_controller` (Interface to simulated actuators): Executes physical containment actions (lock doors, spray water).
    *   `cloud_reporter` (Handles Twilio/External API calls): Reports confirmed threats to authorities.

## 2. The Logic & Behavior Tree

The robot's behavior is managed by a Behavior Tree (using `py_trees`) with the following structure:

`Idle` -> `Patrol` -> `anomaly_detected` -> `Consult_Gemini` -> `Execute_Containment`

*   **Idle:** Default state when not active.
*   **Patrol:** Moves the robot between predefined waypoints.
*   **anomaly_detected:** Checks for sensor spikes (mocked or real).
*   **Consult_Gemini:**
    *   Pauses the robot.
    *   Captures an image.
    *   Sends the image to the Gemini 1.5 Flash API via the `reasoning_node`.
    *   Parses the JSON decision returned by the API.
*   **Execute_Containment:** Executes the action returned by Gemini (e.g., spray water, lock doors).

## 3. The "Gemini Reasoning Node" (Code Skeleton)

The `reasoning_agent.py` node is responsible for interfacing with the Google Gemini API.

**Functionality:**
*   Subscribes to `/camera/image_raw` to get the latest visual data.
*   Subscribes to `/gemini/trigger` to know when to analyze an image.
*   When triggered, it sends the latest image to the Gemini 1.5 Flash API.
*   **System Prompt:** *"You are a safety robot. Analyze this image for [fire, weapon, gas, sparks]. Return ONLY JSON: `{'threat_detected': bool, 'type': str, 'action': str, 'confidence': float}`."*
*   **Output:** Publishes the parsed action to `/robot/command`.

(See `dangcorp/reasoning_agent.py` for the implementation)

## 4. The Simulation Environment Strategy

The simulation is built using Gazebo Fortress (`house.sdf`).

*   **House Model:** A simple house structure defined in `worlds/house.sdf` with walls and rooms.
*   **Visualizing Actions:**
    *   **Fire:** Represented by a red sphere or particle emitter.
    *   **Water Spray:** Simulated by a particle emitter triggered by the `action_controller`.
    *   **Gas Leak:** Represented by a green semi-transparent sphere.
    *   **Locking Doors:** Simulated by changing the color of door models to RED and setting joint velocity to 0.

## 5. The "SURGE" Pitch Narrative

**"Hardware is hard, but safety shouldn't be."**

Dangcorp is revolutionizing home security by decoupling intelligence from expensive hardware. Our **Simulation-First** approach allows us to rapidly prototype and scale sophisticated safety behaviors without the bottleneck of physical manufacturing. By integrating **Google Gemini 1.5 Flash**, we solve the industry's biggest pain point: **False Positives**. Traditional systems can't tell the difference between a romantic candle and a house fire, leading to ignored alarms. Dangcorp's Semantic Security understands *context*—it sees the candle, verifies it's safe, but instantly reacts to an uncontrolled fire or a weapon, taking physical containment actions in milliseconds. We aren't just detecting motion; we are detecting *intent* and *danger*. This is the future of autonomous home safety.
