module.exports = {
  apps: [
    {
      name: "manifold-bot",
      script: ".venv/bin/uvicorn",
      args: "bot.main:app --host 0.0.0.0 --port 3181",
      cwd: "/Users/alexradu/Documents/non-webdev/Tanser/manifold-bot",
      interpreter: "none",
      env: {
        PYTHONUNBUFFERED: "1",
      },
      watch: false,
      autorestart: true,
      restart_delay: 5000,
      max_restarts: 10,
      log_date_format: "YYYY-MM-DD HH:mm:ss",
    },
  ],
};
