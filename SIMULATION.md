# Simulation Environment Strategy

## World File (`house.sdf`)
The simulation takes place in a Gazebo Fortress (Ignition) world defined in `worlds/house.sdf`.

### Environment
*   **Structure:** A simple home layout with walls and a ground plane.
*   **Lighting:** Sun model for realistic rendering.

### Robot Model
*   **Type:** Differential drive robot (Simulated "Security Robot").
*   **Sensors:**
    *   **Camera:** Publishes to `/camera/image_raw`.
    *   **Lidar:** (Optional) for navigation.

### Visual Simulation of Actions
To demonstrate the "Action" phase without complex physics (like fluid dynamics), we use visual cues:

1.  **Fire (Hydro Spray):**
    *   **Trigger:** Action `spray`.
    *   **Visual:** Enable a particle emitter attached to the robot or the fire source to simulate water spraying.

2.  **Intruder (Lock Doors):**
    *   **Trigger:** Action `lock`.
    *   **Visual:** Change the color of door models to **RED** to signify they are locked.

3.  **Gas/Electrical:**
    *   **Trigger:** `close valve` or `cut power`.
    *   **Visual:** Log output to the console and potentially change the color of the specific appliance (e.g., Stove -> Green/Safe).

## Launch Strategy
The `dangcorp_launch.py` script orchestrates the entire system:
1.  Starts Gazebo with `house.sdf`.
2.  Starts `ros_gz_bridge` to connect ROS 2 topics with Ignition topics.
3.  Starts the ROS 2 nodes (`reasoning_agent`, `action_controller`, etc.).
