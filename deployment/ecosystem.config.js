module.exports = {
  apps: [

    {
      name: "knowledge_agent",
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

  deploy: {},
};
