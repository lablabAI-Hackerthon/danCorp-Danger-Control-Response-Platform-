# Dangcorp Architecture & Tech Stack

## OS/Middleware
*   **OS**: Ubuntu 22.04
*   **Middleware**: ROS 2 Humble

## Simulation
*   **Engine**: Gazebo Fortress (Ignition)
*   **Features**: Physics simulation for environmental interaction (water spraying, gas clouds).

## Reasoning Engine
*   **Model**: Google Gemini 1.5 Flash API
*   **Role**: High-level reasoning and semantic analysis of visual data. It processes images to detect threats (fire, weapons, gas, sparks) and provides structured JSON output.

## Node Structure

### 1. `navigation_node` (Nav2 Stack)
*   **Responsibility**: Autonomous navigation, path planning, and obstacle avoidance within the simulated home environment.

### 2. `perception_node` (Camera/Lidar)
*   **Responsibility**: Collection of raw sensor data.
    *   **Camera**: Captures visual data for the reasoning engine.
    *   **Lidar**: Captures depth/spatial data for navigation.

### 3. `reasoning_node` (The Gemini Agent - Brain)
*   **File**: `dangcorp/reasoning_agent.py`
*   **Responsibility**:
    *   Subscribes to `/camera/image_raw`.
    *   Listens for a trigger on `/consult_gemini_trigger`.
    *   Sends the latest image to Gemini 1.5 Flash.
    *   Parses the JSON response (`threat_detected`, `type`, `action`, `confidence`).
    *   Publishes the decision to `/robot/command`.

### 4. `action_controller`
*   **File**: `dangcorp/action_controller.py`
*   **Responsibility**: Interface to simulated actuators.
    *   Subscribes to `/robot/command`.
    *   Executes physical actions in simulation:
        *   **Hydro Spray**: Activates particle effect for fire.
        *   **Lock Doors**: Changes door state/color.
        *   **Cut Power**: Simulates breaker trip.
        *   **Close Valve**: Simulates gas valve closure.

### 5. `cloud_reporter`
*   **File**: `dangcorp/cloud_reporter.py`
*   **Responsibility**: Handles external communications.
    *   Subscribes to `/robot/command` (or a dedicated alert topic).
    *   Simulates API calls to external services (Twilio, Police API, Fire Dept API).
    *   Redacts sensitive data before transmission.

## Logic Flow
The system operates on a Behavior Tree (`dangcorp/behavior_tree_node.py`) that prioritizes emergency response over routine patrol.
1.  **Patrol**: The robot moves through waypoints.
2.  **Anomaly Detection**: If a sensor triggers (or periodically), the robot pauses.
3.  **Consult Gemini**: The robot captures an image and queries the LLM.
4.  **Action**: If a threat is confirmed, the `action_controller` executes containment, and `cloud_reporter` notifies authorities.
