# Dangcorp: Danger Control & Response Platform - Architecture

## Tech Stack

* **OS/Middleware:** Ubuntu 22.04 + ROS 2 Humble.
* **Simulation:** Gazebo Fortress (Ignition) for physics (water spraying, gas clouds).
* **Reasoning Engine:** Google Gemini 1.5 Flash API (for speed and JSON output).

## Node Structure

The system is composed of several ROS 2 nodes, each with a specific responsibility:

### 1. `navigation_node` (Nav2 stack)
* **Responsibility:** Handles autonomous navigation and path planning.
* **Inputs:** `/scan` (Lidar), `/odom` (Odometry), `/map`.
* **Outputs:** `/cmd_vel` (Velocity commands).
* **Note:** This node is integrated via the standard Nav2 stack configuration.

### 2. `perception_node` (Camera/Lidar data collection)
* **Responsibility:** Captures sensor data from the simulation environment.
* **Inputs:** Gazebo Camera sensor.
* **Outputs:** `/camera/image_raw` (RGB images), `/scan` (Laser scan data).
* **Implementation:** Handled by Gazebo sensor plugins and `ros_gz_bridge`.

### 3. `reasoning_node` (`reasoning_agent.py`)
* **Responsibility:** The Gemini Agent - Brain. Acts as the semantic reasoning engine.
* **Inputs:** `/camera/image_raw`, `/consult_gemini_trigger`.
* **Outputs:** `/robot/command` (JSON formatted action command).
* **Logic:** Subscribes to camera images. When triggered by the Behavior Tree, sends the image to Google Gemini 1.5 Flash API for analysis. Parses the JSON response to determine if a threat exists and what action to take.

### 4. `action_controller` (`action_controller.py`)
* **Responsibility:** Interface to simulated actuators.
* **Inputs:** `/robot/command`.
* **Outputs:** Actuator commands (simulated via logging or specific topics like `/cmd_vel` or model plugins).
* **Actions:**
    - **Fire:** Activates Hydro Spray (Particle Emitter).
    - **Intruder:** Locks doors/windows.
    - **Electrical Fault:** Cuts power (Smart Breaker).
    - **Gas Leak:** Closes gas valve.

### 5. `cloud_reporter` (`cloud_reporter.py`)
* **Responsibility:** Handles external communication.
* **Inputs:** `/robot/command` (monitoring for threats).
* **Outputs:** External API calls (Twilio/Email/etc. - Mocked).
* **Logic:** When a threat is detected and confirmed, sends an alert to the appropriate authority (Fire Dept, Police, Owner).

## Data Flow

1. **Simulation:** Robot patrols in Gazebo. Camera captures images.
2. **Behavior Tree:** Detects potential anomaly (or periodically checks) -> Triggers `reasoning_node`.
3. **Reasoning:** `reasoning_node` sends image to Gemini API -> Receives JSON analysis.
4. **Decision:** If threat detected, `reasoning_node` publishes command to `/robot/command`.
5. **Execution:**
    - `action_controller` receives command -> Executes simulated physical response.
    - `cloud_reporter` receives command -> Sends external alert.
