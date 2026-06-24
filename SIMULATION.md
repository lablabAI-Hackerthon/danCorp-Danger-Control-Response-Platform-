### 4. The Simulation Environment Strategy

**Gazebo World (`house.sdf`):**
*   We use a standard home environment (e.g., AWS Robomaker Small House world) modified for our specific scenarios.
*   **Sensors**: The robot is equipped with a simulated RGB camera, LiDAR, and a generic "gas sensor" (simulated by checking distance to a "gas leak" model).

**Visualizing Actions:**
*   **Hydro Spray (Fire):** We use a particle emitter attached to the robot's end-effector. When the "Hydro Spray" action is triggered, we publish a message to enable the emitter, creating a visual spray effect.
*   **Locking Doors (Intruder):** Doors are models with a visual plugin. When the "Lock" command is received, the plugin changes the door frame's color to **Red** and sets the joint velocity limit to 0 (effectively locking it).
*   **Gas Leak (Gas Leak):** A visual "green cloud" model represents gas. When the valve is closed, this model is hidden or scaled down to zero.
*   **Cut Power (Electrical Fault):** A visual sparking effect model represents an electrical arc. When power is cut, the sparking effect is disabled.
