from enum import Enum


class PlayerType(str, Enum):
    HUMAN = "human"
    AGENT = "agent"
    OBSERVER = "observer"


class RoomStatus(str, Enum):
    LOBBY = "LOBBY"
    IN_GAME = "IN_GAME"
    CLOSED = "CLOSED"


class GameStatus(str, Enum):
    CREATED = "CREATED"
    ACTIVE = "ACTIVE"
    FINISHED = "FINISHED"


class GamePhase(str, Enum):
    LOBBY = "LOBBY"
    ROLE_REVEAL = "ROLE_REVEAL"
    ROUND_START = "ROUND_START"
    LEADER_PROPOSAL = "LEADER_PROPOSAL"
    DISCUSSION = "DISCUSSION"
    VOTE = "VOTE"
    VOTE_RESULT = "VOTE_RESULT"
    QUEST_EXECUTION = "QUEST_EXECUTION"
    QUEST_RESULT = "QUEST_RESULT"
    ASSASSINATION = "ASSASSINATION"
    GAME_OVER = "GAME_OVER"


class Alignment(str, Enum):
    GOOD = "good"
    EVIL = "evil"


class RoleName(str, Enum):
    MERLIN = "Merlin"
    PERCIVAL = "Percival"
    LOYAL_SERVANT = "LoyalServant"
    ASSASSIN = "Assassin"
    MINION = "Minion"
    MORGANA = "Morgana"
    MORDRED = "Mordred"
    OBERON = "Oberon"

