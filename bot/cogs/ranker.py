import asyncio
import os
import discord
import traceback

from discord import app_commands
from discord.ext import commands

from bot import ASSET_ROOT
from bot.core.exception import MemberExists, AuthorizationError
from bot.core.service.access.member import Member, MemberProfile
from bot.core.service.access.ranking import Server
from bot.core.service.database import Database
from bot.util.nickname import set_nickname
from bot.util.rolemanager import update_roles

    # TODO
        # 1. Update schema with a role table, this needs to store all current roles for the bot
        # 2. Following commands need completion/Planning
        #   - Recruit
        #   - Enlist
        #   - Rank
        # 3. Plan other commands
        # 4. Recruit and Enlisted default roles needs to be setup as well
        # 5. Setup and list all things required for this bot

class Ranker(commands.Cog):
    def __init__(self, client):
        super().__init__()
        self.client = client
        self._member_access = Member()
        self._server_access = Server()
        self._embed_colour = 0xFF7F50

    # COMMANDS ---------------------------------------------------------------------------------------------------------

    @app_commands.command(name="screen", description=f"Screen member into server, and select their platform")
    async def _screen(self, ctx: discord.Interaction, member: str, name: str, platform: str):
        await ctx.response.defer(ephemeral=True)

        if not await self.has_authorisation(ctx):
            return None

        _member = ctx.guild.get_member(int(member))

        message = discord.Embed(
            title="SCREEN",
            color=self._embed_colour
        )
        
        success = await asyncio.to_thread(self._member_access.add_member, _member.id, name, platform, "RECRUIT")
        if success:
            await set_nickname(_member, name)

            # If successful add some text to embed message
            message.add_field(
                name="", 
                value=f'"{name}" was successfully screened.', 
                inline=True
            )
            message.set_thumbnail(
                url=_member.avatar.url
            )

            # assign roles recruit roles
            await update_roles(ctx, _member, [1525974580433518622])

            return await ctx.followup.send(embed=message, ephemeral=True)
        else:
            # Send failure message
            message.add_field(name="", value=f"Failed to add {_member.mention}", inline=True)
            return await ctx.followup.send(embed=message, ephemeral=True)

    @app_commands.command(name="enlist", description="Enlist a screened recruit")
    async def _enlist(self, ctx: discord.Interaction, member: str, name: str):
        await ctx.response.defer(ephemeral=True)

        if not await self.has_authorisation(ctx):
            return None

        _member = ctx.guild.get_member(int(member))
        rank = await asyncio.to_thread(self._server_access.get_default_rank)
        if rank is None:
            raise RuntimeError("No ranks configured in the database.")

        message = discord.Embed(
            title="ENLIST", 
            color=self._embed_colour
        )

        success = await asyncio.to_thread(
            self._member_access.enlist_member, _member.id, name, rank
        )
        if success:
            _default_rank = self._server_access.get_default_rank()
            
            await set_nickname(_member, name, code=_default_rank.code, abbr=_default_rank.abbreviation)
            await update_roles(ctx, _member, [rank.role_id])
            message.add_field(name="", value=f'{_member.mention} was enlisted as {rank.title} ({rank.abbreviation}).', inline=True)
            message.set_thumbnail(url=_member.display_avatar.url)
        else:
            message.add_field(name="", value=f"{_member.mention} has not been screened yet.", inline=True)

        return await ctx.followup.send(embed=message, ephemeral=True)

    @app_commands.command(name="rename", description=f"Rename a member")
    async def _rename(self, ctx: discord.Interaction, member: str, new_name: str):
        await ctx.response.defer(ephemeral=True)
        
        if not await self.has_authorisation(ctx):
            return None
        
        _member = ctx.guild.get_member(int(member))

        message = discord.Embed(
            title="RENAME"
        )

        success = await asyncio.to_thread(self._member_access.update_name, _member.id, new_name)
        if success:
            await set_nickname(_member, new_name)

            # If successful add some text to embed message
            message.add_field(
                name="", 
                value=f'"{_member.mention}" was successfully renamed.', 
                inline=True
            )
            message.set_thumbnail(
                url=_member.avatar.url
            )
            return await ctx.followup.send(embed=message, ephemeral=True)
        else:
            # Send failure message
            message.add_field(name="", value=f"Failed to rename {_member.mention}", inline=True)
            return await ctx.followup.send(embed=message, ephemeral=True)

    @app_commands.command(name="rank", description="View rank and progression details")
    async def _rank(self, ctx: discord.Interaction):
        await ctx.response.defer(ephemeral=True)
    
        if not await self.has_authorisation(ctx):
            return None
    
        target_id = ctx.guild.get_member(ctx.user.id).id if (ctx.guild and ctx.guild.get_member(ctx.user.id)) else ctx.user.id
        _data: MemberProfile | None = await asyncio.to_thread(
            self._member_access.get_single_member, target_id
        )
    
        if _data is None:
            await ctx.followup.send("No member profile was found for your account.", ephemeral=True)
            return
    
        rank_abbr = _data.rank_abbreviation or "Unranked"
        rank_label = f"{_data.rank_code} - {_data.rank_title}" if (_data.rank_code and _data.rank_title) else (_data.rank_title or rank_abbr)
        next_points = str(_data.next_rank_points) if _data.next_rank_points is not None else "MAX"
    
        message = discord.Embed(
            title="RANK & PROGRESSION",
            colour=discord.Color.red() if _data.barred else self._embed_colour,
        )
        message.add_field(
            name="Operative",
            value=f"{_data.char_name or ctx.user.display_name} | {rank_abbr}",
            inline=False,
        )
        message.add_field(
            name="Rank",
            value=rank_label,
            inline=False,
        )
        message.add_field(
            name="Progression Points",
            value=f"{_data.current_point}/{next_points}",
            inline=False,
        )
    
        if _data.rank_thumbnail:
            message.set_thumbnail(url=_data.rank_thumbnail)
    
        await ctx.followup.send(embed=message, ephemeral=True)
    
    # @app_commands.command(name="reward", description=f"This is a description")
    # async def _reward(self, ctx: discord.Interaction, member: str):
    #     pass

    # @app_commands.command(name="ribbon", description=f"This is a description")
    # async def _ribbon(self, ctx: discord.Interaction, member: str):
    #     pass

    # @app_commands.command(name="bar", description=f"This is a description")
    # async def _bar(self, ctx: discord.Interaction, member: str, status: bool = False):
    #     pass

    # @app_commands.command(name="appoint", description=f"This is a description")
    # async def _appoint(self, ctx: discord.Interaction, member: str, rank: str):
    #     pass

    # @app_commands.command(name="promote", description=f"This is a description")
    # async def _promote(self, ctx: discord.Interaction, member: str):
    #     pass

    # @app_commands.command(name="demote", description=f"This is a description")
    # async def _demote(self, ctx: discord.Interaction, member: str):
    #     pass

    # @app_commands.command(name="loa", description=f"This is a description")
    # async def _leave(self, ctx: discord.Interaction, member: str):
    #     pass

    # AUTO COMPLETION --------------------------------------------------------------------------------------------------

    @_screen.autocomplete('platform')
    async def _find_platforms(self, interaction: discord.Interaction, current: str):
        current_platforms = self.client.settings.get_platforms()
        return \
            [
                app_commands.Choice(name=expected_platform, value=str(platform_id))
                for expected_platform, platform_id in current_platforms.platform.items()
                if current.lower() in expected_platform.lower()
            ][:25]

    @_screen.autocomplete('member')
    async def _find_none_members(self, interaction: discord.Interaction, current: str):
        guild = interaction.guild
        user_id = interaction.user.id

        # Users already in the database
        try:
            rows = await asyncio.to_thread(self._member_access.get_members)
        except Exception as err:
            print(f"DB error in autocomplete: {err}")
            return []
        db_members = {int(row[0]) for row in rows}

        def is_valid(member: discord.Member) -> bool:
            if member.bot or member.id == user_id:
                return False
            if member.id in db_members:
                return False
            return True

        results = []

        if current:
            current_lower = current.lower()

            queried = await guild.query_members(
                query=current,
                limit=100,
                cache=True
            )

            exact, starts, contains = [], [], []

            for m in queried:
                if not is_valid(m):
                    continue

                name = m.display_name.lower()

                if name == current_lower:
                    exact.append(m)
                elif name.startswith(current_lower):
                    starts.append(m)
                elif current_lower in name:
                    contains.append(m)

                if len(exact) + len(starts) + len(contains) >= 25:
                    break

            results = exact + starts + contains

        else:
            # No input: return up to 25 users who are NOT in the database
            for m in guild.members:
                if is_valid(m):
                    results.append(m)

                if len(results) >= 25:
                    break

            results.sort(key=lambda m: m.display_name.lower())

        return [
            app_commands.Choice(
                name=m.display_name,
                value=str(m.id)
            )
            for m in results[:25]
        ]

    @_enlist.autocomplete("member")
    @_rename.autocomplete("member")
    async def _find_members(self, interaction: discord.Interaction, current: str):
        guild = interaction.guild
        user_id = interaction.user.id

        # Users already in the database
        try:
            rows = await asyncio.to_thread(self._member_access.get_members)
        except Exception as err:
            print(f"DB error in autocomplete: {err}")
            return []
        db_members = {int(row[0]) for row in rows}

        def is_valid(member: discord.Member) -> bool:
            if member.bot:
                return False

            if member.id == user_id:
                return False

            # ONLY members that are in the database
            if member.id not in db_members:
                return False

            return True

        results = []

        if current:
            current_lower = current.lower()

            queried = await guild.query_members(
                query=current,
                limit=100,
                cache=True
            )

            exact, starts, contains = [], [], []

            for member in queried:
                if not is_valid(member):
                    continue

                name = member.display_name.lower()

                if name == current_lower:
                    exact.append(member)
                elif name.startswith(current_lower):
                    starts.append(member)
                elif current_lower in name:
                    contains.append(member)

            results = exact + starts + contains

        else:
            # No input: show database members
            for member in guild.members:
                if is_valid(member):
                    results.append(member)

                if len(results) >= 25:
                    break

            results.sort(key=lambda m: m.display_name.lower())

        return [
            app_commands.Choice(
                name=member.display_name[:100],
                value=str(member.id)
            )
            for member in results[:25]
        ]

    # ERROR CHECKING ---------------------------------------------------------------------------------------------------

    @_screen.error
    @_enlist.error
    @_rename.error
    @_rank.error
    async def _error(self, ctx, error):
        file = None
        warning = None
        support = self.client.settings.get_developer()

        embed = discord.Embed(
            title="ERROR",
            color=discord.Color.darker_grey()
        )

        # Check for errors
        if isinstance(error, discord.app_commands.CommandInvokeError):
            error = error.original
        if isinstance(error, MemberExists):
            warning = "warning"
            embed.title = f"Member Error"
            embed.add_field(name="Message", value=str(error), inline=False)
            embed.color = discord.Color.yellow()
        elif isinstance(error, AuthorizationError):
            warning = "warning"
            required_roles = ("\n".join(
                f"{i}. <@&{role_id}>" for i, role_id in enumerate(error.roles, start=1)
            ))
            embed.title = "Authorisation Error"
            embed.add_field(name="Issues", value=str(error), inline=False)
            embed.add_field(name="Required Roles", value=required_roles, inline=False)
            embed.color = discord.Color.yellow()
        elif isinstance(error, Exception):
            warning = "critical"
            embed.title = "Unexpected Error"
            embed.add_field(name="Message", value=str(error), inline=False)
            embed.add_field(name="Contact", value=f'Please contact: <@{support}>', inline=False)
            embed.color = discord.Color.red()
            
            exc = getattr(error, "original", error)
            tb = exc.__traceback__
            
            # TODO
            # This needs to be logged rather
            
            if tb is not None:
                last_frame = traceback.extract_tb(tb)[-1]
                print(
                    f"\n[ERROR] {type(exc).__name__}: {exc} | "
                    f"File: {last_frame.filename} | Line: {last_frame.lineno} | Func: {last_frame.name}"
                    )
            else:
                print(f"[ERROR] {type(exc).__name__}: {exc} (no traceback available)")

        embed.set_footer(text="ERROR DETECTED")

        # Set the thumbnail if any
        if warning is not None:
            path = os.path.join(ASSET_ROOT, "warnings", f"{warning}.png")
            if os.path.exists(path):
                file = discord.File(path, filename=f"{warning}.png")
                embed.set_thumbnail(url=f"attachment://{warning}.png")
        else:
            file = None

        # Send message based on response type
        if not ctx.response.is_done():
            await ctx.response.send_message(embed=embed, file=file, ephemeral=True)
        else:
            await ctx.followup.send(embed=embed, file=file, ephemeral=True)

    async def has_authorisation(self, ctx: discord.Interaction) -> bool:
        user = ctx.user
        command = ctx.command.name
        auth_roles = self.client.settings.get_authorized_roles(command)

        user_roles = \
            (
                [role.id for role in user.roles]
                if isinstance(user, discord.Member)
                else []
            )

        if not any(role in auth_roles for role in user_roles):
            raise AuthorizationError("You are not authorized to use this command.", auth_roles)
        return True

async def setup(client: commands.Bot):
    await client.add_cog(Ranker(client))
