# Architecture & Tech Stack

## OS/Middleware
*   **Operating System:** Ubuntu 22.04 LTS (Jammy Jellyfish)
*   **Middleware:** ROS 2 Humble Hawksbill

## Simulation
*   **Platform:** Gazebo Fortress (Ignition)
*   **Role:** Provides physics simulation for the robot, environment, and hazards (fire, gas).
*   **Features:**
    *   Visual simulation of hazards (e.g., particle emitters for fire/water).
    *   Sensor simulation (Camera, Lidar, Gas sensors).

## Reasoning Engine
*   **Engine:** Google Gemini 1.5 Flash API.
*   **Role:** High-level semantic reasoning and decision making.
*   **Input:** Visual data (images) from the robot's camera.
*   **Output:** Structured JSON commands (`threat_detected`, `type`, `action`, `confidence`).

## Node Structure

### `navigation_node` (Nav2 Stack)
*   **Responsibility:** Handles autonomous navigation, path planning, and obstacle avoidance.
*   **Input:** Lidar scans, Odometry.
*   **Output:** Velocity commands (`cmd_vel`).

### `perception_node` (Camera/Lidar)
*   **Responsibility:** Collects raw sensor data.
*   **Input:** Real/Simulated sensors.
*   **Output:** `/camera/image_raw`, `/scan`.

### `reasoning_node` (The Gemini Agent - Brain)
*   **Responsibility:** Bridges ROS 2 with the Gemini API.
*   **Logic:**
    1.  Subscribes to `/camera/image_raw`.
    2.  Upon trigger, sends image to Gemini 1.5 Flash.
    3.  Parses JSON response.
    4.  Publishes decision to `/robot/command`.

### `action_controller`
*   **Responsibility:** Interface to simulated actuators.
*   **Logic:**
    *   Subscribes to `/robot/command`.
    *   Executes specific actions based on the threat type:
        *   **Fire:** Activate Hydro Spray.
        *   **Intruder:** Lock Doors.
        *   **Electrical:** Cut Power.
        *   **Gas:** Close Valve.

### `cloud_reporter`
*   **Responsibility:** Handles external communications.
*   **Logic:**
    *   Subscribes to `/robot/command`.
    *   Sends API alerts to external services (Twilio, Email, etc.) for authorities or owners.
