using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace CuscuzCounter.Migrations
{
    /// <inheritdoc />
    public partial class AddGuildIdPerServer : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropIndex(
                name: "IX_TrackedMessages_ChannelId",
                table: "TrackedMessages");

            migrationBuilder.DropIndex(
                name: "IX_TrackedMessages_Timestamp",
                table: "TrackedMessages");

            migrationBuilder.DropIndex(
                name: "IX_TrackedMessages_UserId",
                table: "TrackedMessages");

            migrationBuilder.DropIndex(
                name: "IX_CussWords_Word",
                table: "CussWords");

            migrationBuilder.AddColumn<ulong>(
                name: "GuildId",
                table: "TrackedMessages",
                type: "INTEGER",
                nullable: false,
                defaultValue: 1306423000970559539ul);

            migrationBuilder.AddColumn<ulong>(
                name: "GuildId",
                table: "CussWords",
                type: "INTEGER",
                nullable: false,
                defaultValue: 1306423000970559539ul);

            migrationBuilder.CreateIndex(
                name: "IX_TrackedMessages_GuildId_ChannelId",
                table: "TrackedMessages",
                columns: new[] { "GuildId", "ChannelId" });

            migrationBuilder.CreateIndex(
                name: "IX_TrackedMessages_GuildId_Timestamp",
                table: "TrackedMessages",
                columns: new[] { "GuildId", "Timestamp" });

            migrationBuilder.CreateIndex(
                name: "IX_TrackedMessages_GuildId_UserId",
                table: "TrackedMessages",
                columns: new[] { "GuildId", "UserId" });

            migrationBuilder.CreateIndex(
                name: "IX_CussWords_GuildId_Word",
                table: "CussWords",
                columns: new[] { "GuildId", "Word" },
                unique: true);
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropIndex(
                name: "IX_TrackedMessages_GuildId_ChannelId",
                table: "TrackedMessages");

            migrationBuilder.DropIndex(
                name: "IX_TrackedMessages_GuildId_Timestamp",
                table: "TrackedMessages");

            migrationBuilder.DropIndex(
                name: "IX_TrackedMessages_GuildId_UserId",
                table: "TrackedMessages");

            migrationBuilder.DropIndex(
                name: "IX_CussWords_GuildId_Word",
                table: "CussWords");

            migrationBuilder.DropColumn(
                name: "GuildId",
                table: "TrackedMessages");

            migrationBuilder.DropColumn(
                name: "GuildId",
                table: "CussWords");

            migrationBuilder.CreateIndex(
                name: "IX_TrackedMessages_ChannelId",
                table: "TrackedMessages",
                column: "ChannelId");

            migrationBuilder.CreateIndex(
                name: "IX_TrackedMessages_Timestamp",
                table: "TrackedMessages",
                column: "Timestamp");

            migrationBuilder.CreateIndex(
                name: "IX_TrackedMessages_UserId",
                table: "TrackedMessages",
                column: "UserId");

            migrationBuilder.CreateIndex(
                name: "IX_CussWords_Word",
                table: "CussWords",
                column: "Word",
                unique: true);
        }
    }
}
