using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace CuscuzCounter.Migrations
{
    /// <inheritdoc />
    public partial class AddCussWordIsActive : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.AddColumn<bool>(
                name: "IsActive",
                table: "CussWords",
                type: "INTEGER",
                nullable: false,
                defaultValue: false);
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropColumn(
                name: "IsActive",
                table: "CussWords");
        }
    }
}
