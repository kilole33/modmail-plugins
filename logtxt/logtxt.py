import io

import discord
from discord.ext import commands

from core import checks
from core.models import PermissionLevel, getLogger

logger = getLogger(__name__)

TIPOS = {
    "note": "NOTA",
    "internal": "INTERNO",
    "system": "SISTEMA",
    "anonymous": "ANÓNIMO",
}


def fecha(valor):
    return f"{str(valor)[:19]} UTC" if valor else "-"


def persona(datos):
    if not datos:
        return "-"
    return f"{datos.get('name', '?')} ({datos.get('id', '?')})"


def crear_txt(log):
    lineas = [
        f"Ticket:      {log['key']}",
        f"Usuario:     {persona(log.get('recipient'))}",
        f"Abierto:     {fecha(log.get('created_at'))}",
        f"Cerrado:     {fecha(log.get('closed_at'))}",
        f"Cerrado por: {persona(log.get('closer'))}",
        f"Motivo:      {log.get('close_message') or '-'}",
        "-" * 60,
    ]

    for m in log.get("messages", []):
        autor = m.get("author", {})
        rol = "Staff" if autor.get("mod") else "Usuario"
        tipo = TIPOS.get(m.get("type"))
        etiqueta = f" [{tipo}]" if tipo else ""
        editado = " (editado)" if m.get("edited") else ""

        lineas.append("")
        lineas.append(f"[{fecha(m.get('timestamp'))}] {rol} {persona(autor)}{etiqueta}{editado}")
        if m.get("content"):
            lineas.append(m["content"])
        for adjunto in m.get("attachments", []):
            # Los logs antiguos guardan el adjunto como texto (solo la URL)
            if isinstance(adjunto, str):
                lineas.append(f"  Adjunto: {adjunto}")
            else:
                lineas.append(f"  Adjunto: {adjunto.get('filename')} -> {adjunto.get('url')}")

    return "\n".join(lineas) + "\n"


def crear_archivo(log):
    datos = io.BytesIO(crear_txt(log).encode("utf-8"))
    usuario = log.get("recipient", {}).get("id", "usuario")
    return discord.File(datos, filename=f"log-{usuario}-{log['key']}.txt")


class LogTxt(commands.Cog):
    """Entrega los logs de Modmail como archivos .txt"""

    def __init__(self, bot):
        self.bot = bot

    @commands.Cog.listener()
    async def on_thread_close(self, thread, closer, silent, delete_channel, message, scheduled):
        canal = self.bot.log_channel
        if canal is None or thread.channel is None:
            return

        try:
            log = await self.bot.api.get_log(thread.channel.id)
            if not log:
                logger.warning("No hay log para el canal %s.", thread.channel.id)
                return
            await canal.send(f"Transcripción del ticket `{log['key']}`", file=crear_archivo(log))
        except Exception:
            logger.error("No se pudo enviar el log en txt.", exc_info=True)

    @commands.command(name="logtxt")
    @checks.has_permissions(PermissionLevel.SUPPORTER)
    async def logtxt(self, ctx, clave: str = None):
        """
        Descarga un log en .txt.

        `{prefix}logtxt` dentro de un ticket abierto
        `{prefix}logtxt <clave>` para cualquier ticket
        """
        if clave:
            log = await self.bot.api.logs.find_one({"key": clave, "guild_id": str(self.bot.guild_id)})
        else:
            log = await self.bot.api.get_log(ctx.channel.id)

        if not log:
            return await ctx.send("No encontré ese log. Úsalo dentro de un ticket o indica la clave.")

        await ctx.send(file=crear_archivo(log))


async def setup(bot):
    await bot.add_cog(LogTxt(bot))
