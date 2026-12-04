from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy.types import TypeDecorator


class Base(DeclarativeBase):
    pass


class UtcDateTime(TypeDecorator[datetime]):
    """DateTime UTC (naive) que funciona nos dois bancos suportados.

    - SQLite: guarda TEXT no formato do EF Core (`yyyy-MM-dd HH:mm:ss.fffffff`,
      7 casas), que o parser padrão do SQLAlchemy nem sempre aceita. Assim o
      mesmo `cuscuz.db` funciona no bot em C# e neste.
    - PostgreSQL: coluna `TIMESTAMP` normal (sem fuso, sempre UTC).
    """

    impl = DateTime
    cache_ok = True

    def load_dialect_impl(self, dialect):
        if dialect.name == "sqlite":
            return dialect.type_descriptor(Text())
        return dialect.type_descriptor(DateTime())

    def process_bind_param(self, value: datetime | None, dialect):
        if value is None:
            return None
        if value.tzinfo is not None:
            value = value.astimezone(timezone.utc).replace(tzinfo=None)
        if dialect.name == "sqlite":
            return value.strftime("%Y-%m-%d %H:%M:%S.%f") + "0"
        return value

    def process_result_value(self, value, dialect) -> datetime | None:
        if value is None or isinstance(value, datetime):
            return value
        date_part, _, fraction = value.partition(".")
        result = datetime.strptime(date_part, "%Y-%m-%d %H:%M:%S")
        if fraction:
            result = result.replace(microsecond=int((fraction + "000000")[:6]))
        return result


class CussWord(Base):
    __tablename__ = "CussWords"

    id: Mapped[int] = mapped_column("Id", Integer, primary_key=True, autoincrement=True)
    guild_id: Mapped[int] = mapped_column("GuildId", BigInteger, nullable=False)
    is_active: Mapped[bool] = mapped_column("IsActive", Boolean, nullable=False, default=True)
    word: Mapped[str] = mapped_column("Word", String(64), nullable=False, default="")

    __table_args__ = (
        Index("IX_CussWords_GuildId_Word", "GuildId", "Word", unique=True),
    )


class TrackedMessage(Base):
    __tablename__ = "TrackedMessages"

    # ID da mensagem no Discord
    id: Mapped[int] = mapped_column("Id", BigInteger, primary_key=True, autoincrement=False)
    # ID do servidor em que a mensagem foi mandada
    guild_id: Mapped[int] = mapped_column("GuildId", BigInteger, nullable=False)
    # ID do autor
    user_id: Mapped[int] = mapped_column("UserId", BigInteger, nullable=False)
    # ID do canal
    channel_id: Mapped[int] = mapped_column("ChannelId", BigInteger, nullable=False)
    # Data e hora da mensagem (UTC)
    timestamp: Mapped[datetime] = mapped_column("Timestamp", UtcDateTime, nullable=False)

    # Ocorrências encontradas nessa mensagem
    occurrences: Mapped[list[CussOccurrence]] = relationship(
        back_populates="message",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    __table_args__ = (
        Index("IX_TrackedMessages_GuildId_UserId", "GuildId", "UserId"),
        Index("IX_TrackedMessages_GuildId_Timestamp", "GuildId", "Timestamp"),
        Index("IX_TrackedMessages_GuildId_ChannelId", "GuildId", "ChannelId"),
    )


class CussOccurrence(Base):
    __tablename__ = "CussOccurrences"

    id: Mapped[int] = mapped_column("Id", Integer, primary_key=True, autoincrement=True)

    # Mensagem onde o xingamento foi encontrado
    message_id: Mapped[int] = mapped_column(
        "MessageId",
        BigInteger,
        ForeignKey("TrackedMessages.Id", ondelete="CASCADE"),
        nullable=False,
    )
    message: Mapped[TrackedMessage] = relationship(back_populates="occurrences")

    # Xingamento identificado
    cuss_word_id: Mapped[int] = mapped_column(
        "CussWordId",
        Integer,
        ForeignKey("CussWords.Id", ondelete="RESTRICT"),
        nullable=False,
    )
    cuss_word: Mapped[CussWord] = relationship()

    __table_args__ = (
        Index("IX_CussOccurrences_CussWordId", "CussWordId"),
        Index("IX_CussOccurrences_MessageId", "MessageId"),
    )
