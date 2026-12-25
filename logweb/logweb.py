from discord.ext import commands
from motor.motor_asyncio import AsyncIOMotorClient

from core import checks
from core.models import PermissionLevel, getLogger

logger = getLogger(__name__)

LOG_URL = "https://digital.logs.vodka/"


class LogWeb(commands.Cog):
    """Copia los tickets cerrados a tu base de datos para verlos en tu visor"""

    def __init__(self, bot):
        self.bot = bot
        self.ajustes = bot.api.get_plugin_partition(self)
        self.destino = None
        self.anterior = bot.config["log_url"]
        bot.config["log_url"] = LOG_URL

    async def cog_load(self):
        guardado = await self.ajustes.find_one({"_id": "destino"})
        if guardado:
            self.conectar(guardado["uri"])

    def cog_unload(self):
        self.bot.config["log_url"] = self.anterior

    def conectar(self, uri):
        cliente = AsyncIOMotorClient(uri, serverSelectionTimeoutMS=8000)
        self.destino = cliente.modmail_bot.logs

    async def copiar(self, log):
        await self.destino.replace_one({"_id": log["_id"]}, log, upsert=True)

    @commands.Cog.listener()
    async def on_thread_close(self, thread, closer, silent, delete_channel, message, scheduled):
        if self.destino is None or thread.channel is None:
            return
        try:
            log = await self.bot.api.get_log(thread.channel.id)
            if log:
                await self.copiar(log)
        except Exception as e:
            logger.error("No se pudo copiar el ticket: %s", type(e).__name__)

    @commands.command(name="logweb")
    @checks.has_permissions(PermissionLevel.OWNER)
    async def logweb(self, ctx, uri: str):
        """Guarda tu dirección de MongoDB y copia los tickets cerrados"""
        await ctx.message.delete()
        try:
            self.conectar(uri)
            total = 0
            async for log in self.bot.api.logs.find({"bot_id": str(self.bot.user.id), "open": False}):
                await self.copiar(log)
                total += 1
            await self.destino.database.command("ping")
        except Exception as e:
            self.destino = None
            return await ctx.send(f"No pude conectar o copiar ({type(e).__name__}). Revisa la dirección.")

        await self.ajustes.update_one({"_id": "destino"}, {"$set": {"uri": uri}}, upsert=True)
        await ctx.send(f"Listo. Tickets cerrados copiados: {total}")


async def setup(bot):
    await bot.add_cog(LogWeb(bot))
