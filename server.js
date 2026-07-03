const express = require('express');
const http = require('http'); // Required for WebSockets
const { Server } = require('socket.io');
const cors = require('cors');
const bodyParser = require('body-parser');
const { spawn } = require('child_process');

const app = express();
const server = http.createServer(app);
// Initialize WebSocket server
const io = new Server(server, { cors: { origin: '*' } }); 

const PORT = process.env.PORT || 5000;

app.use(cors());
app.use(bodyParser.json());

// Reusable Edge AI Execution Function
const runEdgeInference = (sensorData) => {
    return new Promise((resolve, reject) => {
        const pythonProcess = spawn('python', ['predict.py', JSON.stringify(sensorData)]);
        let dataString = '';

        pythonProcess.stdout.on('data', (data) => dataString += data.toString());
        
        pythonProcess.on('close', () => {
            try {
                resolve(JSON.parse(dataString));
            } catch (error) {
                reject("Failed to parse edge model output");
            }
        });
    });
};

// 1. Standard REST Endpoint (For Manual Overrides)
app.post('/api/predict', async (req, res) => {
    try {
        const result = await runEdgeInference(req.body);
        res.json(result);
    } catch (error) {
        res.status(500).json({ success: false, error });
    }
});

// 2. WebSocket Stream (The "Live Edge" Engine)
let simulationInterval = null;

// Baseline healthy state to add noise to
let liveSensors = {
    air_temperature: 300.0,
    process_temperature: 310.0,
    rotational_speed: 1500.0,
    torque: 40.0,
    tool_wear: 15.0
};

io.on('connection', (socket) => {
    console.log('🟢 Dashboard Connected to Edge Telemetry Stream');

    socket.on('toggle_simulation', (isSimulating) => {
        if (isSimulating) {
            console.log('▶️ Live Simulation Started');
            
            // Run every 2 seconds
            simulationInterval = setInterval(async () => {
                // Generate realistic hardware noise
                liveSensors = {
                    air_temperature: +(liveSensors.air_temperature + (Math.random() * 0.4 - 0.2)).toFixed(1),
                    process_temperature: +(liveSensors.process_temperature + (Math.random() * 0.6 - 0.3)).toFixed(1),
                    rotational_speed: +(liveSensors.rotational_speed + (Math.random() * 40 - 20)).toFixed(0),
                    torque: +(liveSensors.torque + (Math.random() * 2 - 1)).toFixed(1),
                    tool_wear: +(liveSensors.tool_wear + 0.5).toFixed(1) // Tool wear strictly increases over time
                };

                try {
                    // Run AI prediction on the noisy data
                    const prediction = await runEdgeInference(liveSensors);
                    // Blast it to the frontend
                    socket.emit('telemetry_update', { sensors: liveSensors, prediction });
                } catch (e) {
                    console.error("Simulation error");
                }
            }, 2000);
        } else {
            console.log('⏸️ Live Simulation Paused');
            if (simulationInterval) clearInterval(simulationInterval);
        }
    });

    socket.on('disconnect', () => {
        console.log('🔴 Dashboard Disconnected');
        if (simulationInterval) clearInterval(simulationInterval);
    });
});

server.listen(PORT, () => {
    console.log(`🚀 EdgeGuard API & WebSocket Server running on http://localhost:${PORT}`);
});