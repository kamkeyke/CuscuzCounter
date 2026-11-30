using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace CuscuzCounter.Migrations
{
    /// <inheritdoc />
    public partial class AddMessageTracking : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.CreateTable(
                name: "TrackedMessages",
                columns: table => new
                {
                    Id = table.Column<ulong>(type: "INTEGER", nullable: false)
                        .Annotation("Sqlite:Autoincrement", true),
                    UserId = table.Column<ulong>(type: "INTEGER", nullable: false),
                    ChannelId = table.Column<ulong>(type: "INTEGER", nullable: false),
                    Timestamp = table.Column<DateTime>(type: "TEXT", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_TrackedMessages", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "CussOccurrences",
                columns: table => new
                {
                    Id = table.Column<int>(type: "INTEGER", nullable: false)
                        .Annotation("Sqlite:Autoincrement", true),
                    MessageId = table.Column<ulong>(type: "INTEGER", nullable: false),
                    CussWordId = table.Column<int>(type: "INTEGER", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_CussOccurrences", x => x.Id);
                    table.ForeignKey(
                        name: "FK_CussOccurrences_CussWords_CussWordId",
                        column: x => x.CussWordId,
                        principalTable: "CussWords",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                    table.ForeignKey(
                        name: "FK_CussOccurrences_TrackedMessages_MessageId",
                        column: x => x.MessageId,
                        principalTable: "TrackedMessages",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateIndex(
                name: "IX_CussOccurrences_CussWordId",
                table: "CussOccurrences",
                column: "CussWordId");

            migrationBuilder.CreateIndex(
                name: "IX_CussOccurrences_MessageId",
                table: "CussOccurrences",
                column: "MessageId");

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
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "CussOccurrences");

            migrationBuilder.DropTable(
                name: "TrackedMessages");
        }
    }
}
