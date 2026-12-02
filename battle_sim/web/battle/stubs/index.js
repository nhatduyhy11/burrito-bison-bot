// Diagnostics and network stubs for the isolated battle page (this page only).
//   - console.error keeps stacks; ?trace=Module.method records the first throw with its stack
//   - SocketMgr / GameRoomSocket.send   -> logged, never sent (there is no socket anyway)
//   - PlayerModule.getMultiPlayerData   -> resolved at once (player data comes from StartGameP)
//   - PlayerModule.playerInfo           -> playerId + name, plus derma (worn Summoner skin): profile, else capture
//   - PlayerModule base-info cache      -> the other players (Đêm Đỏ guest) with their capture name + derma
//   - BuildProxy.QuitRoomRequest        -> recorded, answered locally with the client's own result
//   - BuildProxy.SetPauseRequest        -> answered locally (pause button / pause panel)

export * from "./diagnostics.js";
export * from "./server.js";
export * from "./play.js";
