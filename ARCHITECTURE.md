# Architecture & Tech Stack

## 1. Operating System & Middleware
*   **OS:** Ubuntu 22.04 LTS (Jammy Jellyfish)
*   **Middleware:** ROS 2 Humble Hawksbill

## 2. Simulation Environment
*   **Simulator:** Gazebo Fortress (Ignition)
*   **Features:**
    *   Physics simulation for robot dynamics (differential drive).
    *   Visual simulation for environmental hazards (fire, gas clouds).
    *   Sensor simulation (Camera, Lidar).

## 3. Reasoning Engine
*   **Engine:** Google Gemini 1.5 Flash API
*   **Role:** High-level cognitive reasoning and semantic analysis of visual data.
*   **Input:** Raw images from the robot's camera.
*   **Output:** Structured JSON decision frames (`threat_detected`, `type`, `action`, `confidence`).

## 4. Node Structure & Responsibilities

### `navigation_node` (Nav2 Stack)
*   **Responsibility:** Autonomous navigation, path planning, and obstacle avoidance.
*   **Input:** Odometry, Lidar scans, Goal pose.
*   **Output:** Velocity commands (`cmd_vel`).

### `perception_node` (Camera/Lidar)
*   **Responsibility:** Raw data collection and preprocessing.
*   **Input:** Hardware drivers or Simulation plugins.
*   **Output:**
    *   `/camera/image_raw`: RGB images for visual analysis.
    *   `/scan`: 2D Laser scans for mapping/navigation.

### `reasoning_agent` (The Brain)
*   **Responsibility:** Interfacing with the Gemini API for threat assessment.
*   **Input:**
    *   `/camera/image_raw`: Image stream (sampled on trigger).
    *   `/consult_gemini_trigger`: Signal to initiate analysis.
*   **Output:**
    *   `/robot/command`: JSON-formatted action directives.

### `action_controller` (Actuator Interface)
*   **Responsibility:** Translating high-level commands into simulated physical actions.
*   **Input:** `/robot/command`
*   **Output:**
    *   Simulated effectors (e.g., enable particle emitter for spray, change model color for lock).
    *   Robot motion commands (e.g., stop, move to safe zone).

### `cloud_reporter` (External Comms)
*   **Responsibility:** Handling external notifications and API calls.
*   **Input:** `/robot/command` (monitoring for threats).
*   **Output:**
    *   External API requests (Twilio, Email, Police API).
    *   Logging/Audit trail.
