from discord.ext import commands
 
LOG_URL = "https://digital.logs.vodka/"
 
 
class LogUrl(commands.Cog):
    """Cambia la dirección de los enlaces de logs"""
 
    def __init__(self, bot):
        self.bot = bot
        self.anterior = bot.config["log_url"]
        bot.config["log_url"] = LOG_URL
 
    def cog_unload(self):
        self.bot.config["log_url"] = self.anterior
 
 
async def setup(bot):
    await bot.add_cog(LogUrl(bot))
 
