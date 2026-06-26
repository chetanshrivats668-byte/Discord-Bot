import os
import time
from aiohttp import web

START_TIME = time.time()

async def handle_index(request):
    try:
        # Check if the static HTML exists, otherwise return a simple status message
        html_path = os.path.join("static", "index.html")
        if os.path.exists(html_path):
            with open(html_path, "r", encoding="utf-8") as f:
                return web.Response(text=f.read(), content_type="text/html")
        return web.Response(
            text="<h1>AI Discord Bot is running!</h1><p>Dashboard HTML not found at static/index.html.</p>",
            content_type="text/html"
        )
    except Exception as e:
        return web.Response(text=f"Error loading dashboard: {str(e)}", status=500)

async def handle_api_stats(request):
    bot = request.app.get("bot")
    uptime_seconds = time.time() - START_TIME
    
    status = "starting"
    total_guilds = 0
    total_members = 0
    latency = 0
    bot_name = "AI Discord Bot"
    bot_avatar = "https://cdn.discordapp.com/embed/avatars/0.png"
    
    if bot:
        if bot.is_ready():
            status = "online"
        try:
            total_guilds = len(bot.guilds)
            total_members = sum(guild.member_count for guild in bot.guilds if guild.member_count)
            if bot.latency is not None and bot.latency == bot.latency:  # check for NaN
                latency = round(bot.latency * 1000)
        except Exception:
            pass
            
        if bot.user:
            bot_name = bot.user.name
            if bot.user.display_avatar:
                bot_avatar = str(bot.user.display_avatar.url)
                
    try:
        import psutil
        process = psutil.Process(os.getpid())
        memory_use = f"{round(process.memory_info().rss / 1024 ** 2, 2)} MB"
    except Exception:
        memory_use = "N/A"
        
    data = {
        "status": status,
        "uptime": int(uptime_seconds),
        "guilds": total_guilds,
        "users": total_members,
        "latency": latency,
        "memory": memory_use,
        "bot_name": bot_name,
        "bot_avatar": bot_avatar
    }
    return web.json_response(data)

async def handle_api_logs(request):
    log_file_path = os.path.join("logs", "bot.log")
    logs = []
    if os.path.exists(log_file_path):
        try:
            with open(log_file_path, "r", encoding="utf-8", errors="ignore") as f:
                lines = f.readlines()
                logs = [line.strip() for line in lines[-50:]]
        except Exception as e:
            logs = [f"Error reading logs: {str(e)}"]
    else:
        logs = ["Log file does not exist yet. Bot is starting up..."]
    return web.json_response({"logs": logs})

async def handle_api_chat(request):
    bot = request.app.get("bot")
    if not bot:
        return web.json_response({"response": "Error: Bot is not initialized yet."}, status=500)
        
    try:
        data = await request.json()
        message = data.get("message", "").strip()
        if not message:
            return web.json_response({"response": "Error: Message is empty."}, status=400)
            
        if hasattr(bot, "ai") and bot.ai:
            response = await bot.ai.generate_response([{"role": "user", "content": message}])
            return web.json_response({"response": response})
        else:
            return web.json_response({"response": "Error: AI Service is not available on this bot instance."}, status=500)
    except Exception as e:
        return web.json_response({"response": f"Error calling AI Service: {str(e)}"}, status=500)

async def start_web_server(bot=None):
    app = web.Application()
    app["bot"] = bot
    
    app.router.add_get("/", handle_index)
    app.router.add_get("/api/stats", handle_api_stats)
    app.router.add_get("/api/logs", handle_api_logs)
    app.router.add_post("/api/chat", handle_api_chat)
    
    runner = web.AppRunner(app)
    await runner.setup()
    
    port = int(os.environ.get("PORT", 8080))
    site = web.TCPSite(runner, "0.0.0.0", port)
    
    await site.start()
    print(f"Keep-alive web server started on port {port}")
