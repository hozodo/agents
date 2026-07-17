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
      cwd: path.join(__dirname, "deployment"),
      script: "know_agent_app.js",
      instances: 1,
      autorestart: true,
      watch: false,
      max_memory_restart: "1G",
      exec_mode: "cluster",
      env: {
        NODE_ENV: "development",
      },
      env_production: {
        NODE_ENV: "production",
      },
    },

  ],
};
