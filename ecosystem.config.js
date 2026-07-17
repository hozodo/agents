const path = require("path");
module.exports = {
  apps: [
    {
      name: "backend",
      cwd: __dirname,
      script: "python",
      args: "-m uvicorn backend_v2:app",
      interpreter: "none",
    },
     {
      name: "frontend",
      cwd: path.join(__dirname, "frontend", "know-repo"),
      script: "node",
      args: "node_modules/react-scripts/bin/react-scripts.js start",
      interpreter: "none",
      env: {
        PORT: "3002"
      }
    },
  ],
};
