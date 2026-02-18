# Dangcorp: Danger Control & Response Platform

**"Simulation-First" MVP for Autonomous Home Safety**

## Overview
Dangcorp is an autonomous home safety robot platform that uses ROS 2, Gazebo Simulation, and Google Gemini 1.5 Flash for high-level reasoning and semantic security.

## Project Structure
*   `dangcorp/`: ROS 2 package containing the nodes.
    *   `reasoning_agent.py`: Interfaces with Gemini API.
    *   `behavior_tree_node.py`: Manages robot behavior using `py_trees`.
    *   `action_controller.py`: Executes simulated actions.
    *   `cloud_reporter.py`: Handles external alerts.
*   `launch/`: Launch files.
    *   `dangcorp_launch.py`: Launches the simulation, bridge, and nodes.
*   `worlds/`: Gazebo simulation worlds.
    *   `house.sdf`: The simulated home environment with robot and threats.
*   `ARCHITECTURE.md`: Detailed architecture documentation.
*   `SURGE_PITCH.md`: The product pitch.

## Prerequisites
*   Ubuntu 22.04
*   ROS 2 Humble
*   Gazebo Fortress (Ignition)
*   `ros_gz_bridge`
*   Python dependencies: `google-generativeai`, `py_trees`, `Pillow`

## Installation
1.  Clone the repository into your ROS 2 workspace `src/` directory.
2.  Install dependencies:
    ```bash
    pip install -r requirements.txt
    ```
3.  Build the package:
    ```bash
    colcon build --packages-select dangcorp
    source install/setup.bash
    ```

## Usage
1.  Set your Google API Key:
    ```bash
    export GOOGLE_API_KEY="your_api_key_here"
    ```
2.  Launch the system:
    ```bash
    ros2 launch dangcorp dangcorp_launch.py
    ```
3.  Trigger a simulated anomaly (in another terminal):
    ```bash
    ros2 topic pub /simulated_anomaly std_msgs/msg/Bool "{data: true}" --once
    ```
    This will trigger the behavior tree to consult Gemini with the current camera view.

## Architecture
See [ARCHITECTURE.md](ARCHITECTURE.md) for details on the tech stack and node responsibilities.

## Pitch
See [SURGE_PITCH.md](SURGE_PITCH.md) for the product narrative.
