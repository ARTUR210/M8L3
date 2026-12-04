import json
import os
import re
from pathlib import Path

import discord
from discord import app_commands
from discord.ext import commands
from dotenv import load_dotenv

from database import create_ticket, init_db, list_tickets, update_ticket_status

load_dotenv()

TOKEN = os.getenv("DISCORD_TOKEN")


def load_faq() -> list[dict]:
    faq_path = Path("faq.json")
    if not faq_path.exists():
        return []
    with faq_path.open("r", encoding="utf-8") as f:
        return json.load(f)


FAQ_LIST = load_faq()

DEPT_LABELS = {
    "programmer": "Programmer (Website & Pembayaran)",
    "product": "Layanan Produk (Paket, ID Game & Voucher)",
}


def find_matching_faq(text: str) -> dict | None:
    lowered = text.lower()
    best_match = None
    best_score = 0

    for item in FAQ_LIST:
        score = 0
        for kw in item.get("keywords", []):
            clean_kw = kw.strip().lower()
            if not clean_kw:
                continue
            pattern = r"\b" + re.escape(clean_kw) + r"\b"
            if re.search(pattern, lowered):
                score += 1
        if score > best_score:
            best_score = score
            best_match = item

    return best_match if best_score > 0 else None


def is_admin_member(member: discord.abc.User | discord.Member) -> bool:
    if not isinstance(member, discord.Member):
        return False
    perms = member.guild_permissions
    return perms.administrator or perms.manage_guild


def is_admin_user(interaction: discord.Interaction) -> bool:
    if not interaction.guild:
        return False
    return is_admin_member(interaction.user)


def build_bantuan_embed() -> discord.Embed:
    faq_summary = (
        "\n".join(f"• **{item['title']}**" for item in FAQ_LIST)
        or "Belum ada data FAQ."
    )
    return discord.Embed(
        title="Pusat Bantuan KoinKilat",
        description=(
            "Ketik pertanyaan kamu di chat untuk mendapat jawaban FAQ otomatis, "
            "atau pilih departemen spesialis di bawah jika butuh bantuan lanjutan:\n\n"
            f"{faq_summary}"
        ),
        color=discord.Color.gold(),
    )


def build_help_embed() -> discord.Embed:
    embed = discord.Embed(
        title="Daftar Perintah KoinKilat",
        description="Semua perintah di bawah bisa dipakai lewat **Slash Command (`/`)** maupun **Auto-Chat** langsung di obrolan:",
        color=discord.Color.blue(),
    )
    embed.add_field(
        name="Perintah Pengguna (Slash / Chat)",
        value=(
            "• `/bantuan` atau ketik `bantuan` / `menu` — Membuka menu FAQ dan tombol spesialis\n"
            "• `/help` atau ketik `help` / `perintah` — Menampilkan daftar perintah ini"
        ),
        inline=False,
    )
    embed.add_field(
        name="Perintah Admin / Spesialis (Slash / Chat)",
        value=(
            "• `/tickets [status]` atau ketik `tickets` / `tickets open` / `tickets in_progress` / `tickets resolved`\n"
            "• `/proses <id>` atau ketik `proses #1` / `ambil #1` / `kerjakan #1`\n"
            "• `/selesai <id> [catatan]` atau ketik `selesai #1` / `selesai #1 sudah topup ulang`"
        ),
        inline=False,
    )
    return embed


def build_tickets_embed(status: str | None = None) -> discord.Embed | None:
    rows = list_tickets(status=status, limit=10)
    if not rows:
        return None
    lines = [
        f"**#{r['id']}** | `{r['department']}` | `{r['status']}` | {r['username']}: {r['question'][:60]}"
        for r in rows
    ]
    title = f"Daftar Tiket Spesialis ({status})" if status else "Daftar Tiket Spesialis"
    return discord.Embed(
        title=title,
        description="\n".join(lines),
        color=discord.Color.teal(),
    )


class EscalationModal(discord.ui.Modal):
    def __init__(self, department: str, default_question: str = ""):
        dept_label = DEPT_LABELS.get(department, department)
        title = f"Kirim ke {dept_label}"[:45]
        super().__init__(title=title)
        self.department = department

        self.game_or_order = discord.ui.TextInput(
            label="Nama Game / Nomor Pesanan (Opsional)",
            placeholder="Contoh: Mobile Legends / INV-20261127-001",
            required=False,
            max_length=100,
        )
        self.question = discord.ui.TextInput(
            label="Detail Pertanyaan / Kendala",
            style=discord.TextStyle.paragraph,
            placeholder="Jelaskan masalah yang kamu alami...",
            default=default_question[:1000] if default_question else None,
            required=True,
            max_length=1000,
        )

        self.add_item(self.game_or_order)
        self.add_item(self.question)

    async def on_submit(self, interaction: discord.Interaction) -> None:
        question_text = (self.question.value or "").strip()
        if not question_text:
            await interaction.response.send_message(
                "Detail pertanyaan atau kendala tidak boleh kosong.",
                ephemeral=True,
            )
            return

        order_text = (self.game_or_order.value or "").strip()

        try:
            ticket_id = create_ticket(
                user_id=str(interaction.user.id),
                username=str(interaction.user),
                department=self.department,
                question=question_text,
                game_or_order=order_text,
            )
        except Exception as exc:
            print(f"[ERROR] Gagal membuat tiket: {exc}")
            await interaction.response.send_message(
                "Terjadi kendala saat menyimpan tiket ke database. Silakan coba lagi.",
                ephemeral=True,
            )
            return

        dept_label = DEPT_LABELS.get(self.department, self.department)
        await interaction.response.send_message(
            f"Laporan kamu sudah tercatat sebagai **Tiket #{ticket_id}** untuk **{dept_label}**.",
            ephemeral=True,
        )


class SpecialistView(discord.ui.View):
    def __init__(self, default_question: str = ""):
        super().__init__(timeout=None)
        self.default_question = default_question

    @discord.ui.button(
        label="Lapor ke Programmer",
        style=discord.ButtonStyle.danger,
        custom_id="koinkilat_btn_programmer",
    )
    async def to_programmer(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ) -> None:
        await interaction.response.send_modal(
            EscalationModal(
                department="programmer", default_question=self.default_question
            )
        )

    @discord.ui.button(
        label="Lapor ke Layanan Produk",
        style=discord.ButtonStyle.primary,
        custom_id="koinkilat_btn_product",
    )
    async def to_product(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ) -> None:
        await interaction.response.send_modal(
            EscalationModal(
                department="product", default_question=self.default_question
            )
        )


class KoinKilatBot(commands.Bot):
    def __init__(self) -> None:
        intents = discord.Intents.default()
        intents.message_content = True
        super().__init__(command_prefix="!", intents=intents)
        self._synced_once = False

    async def setup_hook(self) -> None:
        init_db()
        self.add_view(SpecialistView())


bot = KoinKilatBot()


@bot.event
async def on_ready() -> None:
    if not bot._synced_once:
        await bot.tree.sync()
        bot._synced_once = True
    print(f"Bot KoinKilat aktif sebagai {bot.user}")


@bot.event
async def on_message(message: discord.Message) -> None:
    if message.author.bot:
        return

    if message.attachments:
        audio_exts = (".ogg", ".mp3", ".wav", ".m4a")
        if any(att.filename.lower().endswith(audio_exts) for att in message.attachments):
            embed = discord.Embed(
                title="Pesan Suara Terdeteksi",
                description=(
                    "Fitur transkripsi suara otomatis belum diaktifkan pada mode dasar ini. "
                    "Silakan kirimkan pertanyaan dalam bentuk **teks** atau pilih departemen spesialis di bawah."
                ),
                color=discord.Color.blurple(),
            )
            await message.reply(
                embed=embed, view=SpecialistView(), mention_author=False
            )
            return

    if message.content.startswith("!"):
        await bot.process_commands(message)
        return

    text = message.content.strip()
    lowered = text.lower()

    # 1. Auto-Chat: /help (ketik "help" atau "perintah")
    if re.fullmatch(r"/?(?:help|perintah)", lowered):
        await message.reply(embed=build_help_embed(), mention_author=False)
        return

    # 2. Auto-Chat: /bantuan (ketik "bantuan" atau "menu")
    if re.fullmatch(r"/?(?:bantuan|menu)", lowered):
        await message.reply(
            embed=build_bantuan_embed(), view=SpecialistView(), mention_author=False
        )
        return

    # 3. Auto-Chat Admin: /tickets [status]
    tickets_match = re.fullmatch(
        r"/?(?:tickets|tiket)(?:\s+(open|in_progress|in progress|resolved))?",
        lowered,
    )
    if tickets_match:
        if not is_admin_member(message.author):
            await message.reply(
                "Perintah ini khusus untuk admin/pengelola server.",
                mention_author=False,
            )
            return
        raw_status = tickets_match.group(1)
        selected_status = raw_status.replace(" ", "_") if raw_status else None
        embed = build_tickets_embed(selected_status)
        if not embed:
            await message.reply(
                "Tidak ada data tiket yang cocok.", mention_author=False
            )
        else:
            await message.reply(embed=embed, mention_author=False)
        return

    # 4. Auto-Chat Admin: /proses <ticket_id>
    proses_match = re.search(
        r"(?:^|\b)/?(?:proses|ambil|kerjakan)\s+#?(\d+)\b",
        lowered,
    )
    if proses_match:
        if not is_admin_member(message.author):
            await message.reply(
                "Perintah ini khusus untuk admin/pengelola server.",
                mention_author=False,
            )
            return
        ticket_id = int(proses_match.group(1))
        if update_ticket_status(ticket_id, "in_progress"):
            await message.reply(
                f"Tiket **#{ticket_id}** sedang diproses (`in_progress`).",
                mention_author=False,
            )
        else:
            await message.reply(
                f"Tiket **#{ticket_id}** tidak ditemukan.", mention_author=False
            )
        return

    # 5. Auto-Chat Admin: /selesai <ticket_id> [catatan]
    selesai_match = re.match(
        r"^/?(?:selesai|tutup|resolve)\s+#?(\d+)(?:\s+(.+))?$",
        text,
        flags=re.IGNORECASE,
    )
    if selesai_match:
        if not is_admin_member(message.author):
            await message.reply(
                "Perintah ini khusus untuk admin/pengelola server.",
                mention_author=False,
            )
            return
        ticket_id = int(selesai_match.group(1))
        catatan = (selesai_match.group(2) or "").strip() or None
        if update_ticket_status(ticket_id, "resolved", resolution_note=catatan):
            note_info = f" (Catatan: {catatan})" if catatan else ""
            await message.reply(
                f"Tiket **#{ticket_id}** telah ditandai sebagai `resolved`{note_info}.",
                mention_author=False,
            )
        else:
            await message.reply(
                f"Tiket **#{ticket_id}** tidak ditemukan.", mention_author=False
            )
        return

    # 6. Auto-Chat FAQ Pengguna
    matched = find_matching_faq(text)
    if matched:
        embed = discord.Embed(
            title=f"FAQ: {matched['title']}",
            description=matched["answer"],
            color=discord.Color.green(),
        )
        embed.set_footer(
            text="Belum terbantu? Klik tombol di bawah untuk meneruskan ke spesialis."
        )
        await message.reply(
            embed=embed,
            view=SpecialistView(default_question=text),
            mention_author=False,
        )


@bot.tree.command(
    name="bantuan", description="Buka menu FAQ dan bantuan spesialis KoinKilat"
)
async def bantuan(interaction: discord.Interaction) -> None:
    await interaction.response.send_message(
        embed=build_bantuan_embed(), view=SpecialistView()
    )


@bot.tree.command(
    name="tickets", description="[Admin] Lihat daftar tiket eskalasi spesialis"
)
@app_commands.describe(status="Filter status: open, in_progress, atau resolved")
@app_commands.choices(
    status=[
        app_commands.Choice(name="Open", value="open"),
        app_commands.Choice(name="In Progress", value="in_progress"),
        app_commands.Choice(name="Resolved", value="resolved"),
    ]
)
async def tickets(
    interaction: discord.Interaction, status: app_commands.Choice[str] | None = None
) -> None:
    if not is_admin_user(interaction):
        await interaction.response.send_message(
            "Command ini khusus untuk admin/pengelola server.", ephemeral=True
        )
        return

    selected_status = status.value if status else None
    embed = build_tickets_embed(selected_status)
    if not embed:
        await interaction.response.send_message(
            "Tidak ada data tiket yang cocok.", ephemeral=True
        )
        return

    await interaction.response.send_message(embed=embed, ephemeral=True)


@bot.tree.command(
    name="proses", description="[Admin] Tandai tiket sedang diproses (in_progress)"
)
@app_commands.describe(ticket_id="ID tiket yang sedang dikerjakan")
async def proses(interaction: discord.Interaction, ticket_id: int) -> None:
    if not is_admin_user(interaction):
        await interaction.response.send_message(
            "Command ini khusus untuk admin/pengelola server.", ephemeral=True
        )
        return

    updated = update_ticket_status(ticket_id, "in_progress")
    if updated:
        await interaction.response.send_message(
            f"Tiket **#{ticket_id}** sedang diproses (`in_progress`)."
        )
    else:
        await interaction.response.send_message(
            f"Tiket **#{ticket_id}** tidak ditemukan.", ephemeral=True
        )


@bot.tree.command(name="selesai", description="[Admin] Tandai tiket sebagai resolved")
@app_commands.describe(
    ticket_id="ID tiket yang ingin ditutup", catatan="Catatan penyelesaian (opsional)"
)
async def selesai(
    interaction: discord.Interaction, ticket_id: int, catatan: str | None = None
) -> None:
    if not is_admin_user(interaction):
        await interaction.response.send_message(
            "Command ini khusus untuk admin/pengelola server.", ephemeral=True
        )
        return

    updated = update_ticket_status(ticket_id, "resolved", resolution_note=catatan)
    if updated:
        await interaction.response.send_message(
            f"Tiket **#{ticket_id}** telah ditandai sebagai `resolved`."
        )
    else:
        await interaction.response.send_message(
            f"Tiket **#{ticket_id}** tidak ditemukan.", ephemeral=True
        )


@bot.tree.command(
    name="help", description="Lihat daftar semua perintah bot KoinKilat"
)
async def help_command(interaction: discord.Interaction) -> None:
    await interaction.response.send_message(embed=build_help_embed(), ephemeral=True)


if __name__ == "__main__":
    if not TOKEN:
        raise RuntimeError("DISCORD_TOKEN belum diatur di file .env")
    bot.run(TOKEN)