# SURGE Pitch: Dangcorp - Simulation-First Semantic Security

**The Problem:** Traditional home security systems rely on dumb motion sensors, leading to constant false alarms (a pet triggers the alarm, a shadow moves). They can't distinguish a candle from a house fire or a delivery person from an armed intruder. Hardware prototyping is expensive and slow.

**The Solution:** Dangcorp is a "Simulation-First" autonomous home safety robot powered by **ROS 2** and **Google Gemini 1.5 Flash**. By simulating the entire environment in **Gazebo**, we can rapidly iterate on complex scenarios like fire suppression and gas leak containment without risking physical hardware. Our core innovation is **Semantic Security**: instead of just detecting pixels, our robot *understands* context using Gemini's visual reasoning. It sees a fire and knows to spray water; it sees an intruder and locks the doors. This approach allows us to scale logic instantly and deploy a truly intelligent guardian that reduces false positives to near zero.

**Why simulation-first?** It allows us to validate safety-critical behaviors (like spraying water or cutting power) safely and cost-effectively before deployment.
