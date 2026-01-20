import discord
from discord.ext import commands
from PIL import Image, ImageDraw, ImageFont
import random
import io
import time
import os

# ================== EINSTELLUNGEN ==================
VERIFY_ROLE_ID = 1462539705559154798  # <-- HIER DEINE VERIFIED-ROLLEN-ID
CAPTCHA_TIMEOUT = 60  # Sekunden
# ===================================================

# Token kommt aus der Environment Variable (Railway / Render / lokal)
TOKEN = os.getenv("DISCORD_TOKEN")

intents = discord.Intents.default()
intents.members = True

bot = commands.Bot(command_prefix="!", intents=intents)

# user_id : (lösung, zeitstempel)
captcha_cache = {}

# ---------------- CAPTCHA BILD ----------------
def generate_captcha():
    text = ''.join(random.choices("ABCDEFGHJKLMNPQRSTUVWXYZ23456789", k=6))

    img = Image.new("RGB", (260, 100), (25, 25, 25))
    draw = ImageDraw.Draw(img)

    try:
        font = ImageFont.truetype("arial.ttf", 42)
    except:
        font = ImageFont.load_default()

    for i, char in enumerate(text):
        draw.text(
            (20 + i * 38, random.randint(15, 35)),
            char,
            fill=(random.randint(120,255), random.randint(120,255), random.randint(120,255)),
            font=font
        )

    for _ in range(25):
        draw.line(
            (
                random.randint(0, 260), random.randint(0, 100),
                random.randint(0, 260), random.randint(0, 100)
            ),
            fill=(255, 255, 255),
            width=1
        )

    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    buffer.seek(0)

    return text, buffer

# ---------------- MODAL ----------------
class CaptchaModal(discord.ui.Modal, title="🔐 CAPTCHA"):
    answer = discord.ui.TextInput(
        label="Code aus dem Bild eingeben",
        placeholder="Großbuchstaben & Zahlen",
        required=True
    )

    async def on_submit(self, interaction: discord.Interaction):
        data = captcha_cache.get(interaction.user.id)

        if not data:
            await interaction.response.send_message(
                "❌ CAPTCHA abgelaufen.", ephemeral=True
            )
            return

        solution, created = data

        if time.time() - created > CAPTCHA_TIMEOUT:
            captcha_cache.pop(interaction.user.id)
            await interaction.user.kick(reason="CAPTCHA Timeout")
            return

        if self.answer.value.upper() == solution:
            role = interaction.guild.get_role(VERIFY_ROLE_ID)
            await interaction.user.add_roles(role)
            captcha_cache.pop(interaction.user.id)

            await interaction.response.send_message(
                "✅ Du wurdest erfolgreich verifiziert!",
                ephemeral=True
            )
        else:
            captcha_cache.pop(interaction.user.id)
            await interaction.user.kick(reason="CAPTCHA falsch")

# ---------------- VIEW ----------------
class VerifyView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(
        label="✅ Verify",
        style=discord.ButtonStyle.success,
        custom_id="verify_button"
    )
    async def verify(self, interaction: discord.Interaction, button: discord.ui.Button):
        solution, image = generate_captcha()
        captcha_cache[interaction.user.id] = (solution, time.time())

        file = discord.File(image, filename="captcha.png")

        await interaction.response.send_message(
            f"🧠 **CAPTCHA**\nDu hast **{CAPTCHA_TIMEOUT} Sekunden** Zeit.",
            file=file,
            ephemeral=True
        )

        await interaction.followup.send_modal(CaptchaModal())

# ---------------- READY ----------------
@bot.event
async def on_ready():
    print(f"✅ Bot online als {bot.user}")
    bot.add_view(VerifyView())

    try:
        synced = await bot.tree.sync()
        print(f"🔁 Slash Commands synchronisiert ({len(synced)})")
    except Exception as e:
        print("❌ Slash Sync Fehler:", e)

# ---------------- SLASH COMMAND ----------------
@bot.tree.command(
    name="setup_verification",
    description="Erstellt das Verify-System mit CAPTCHA"
)
@commands.has_permissions(administrator=True)
async def setup_verification(interaction: discord.Interaction):
    embed = discord.Embed(
        title="🔐 Verifizierung",
        description="Klicke auf **Verify** und löse das CAPTCHA.",
        color=discord.Color.red()
    )

    await interaction.response.send_message(
        embed=embed,
        view=VerifyView()
    )

# ---------------- START ----------------
if not TOKEN:
    raise ValueError("DISCORD_TOKEN wurde nicht gesetzt!")

bot.run(TOKEN)
