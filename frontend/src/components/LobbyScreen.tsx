import React, { useEffect, useState } from 'react';
import { Users, Plus, Lock, Globe, KeyRound, RefreshCw, LogOut, ArrowRight } from 'lucide-react';
import { api } from '../services/api';
import { Room, User } from '../types';

interface LobbyScreenProps {
  token: string;
  user: User;
  onSelectRoom: (room: Room) => void;
  onLogout: () => void;
}

export const LobbyScreen: React.FC<LobbyScreenProps> = ({
  token,
  user,
  onSelectRoom,
  onLogout
}) => {
  const [rooms, setRooms] = useState<Room[]>([]);
  const [loading, setLoading] = useState(true);
  const [newRoomName, setNewRoomName] = useState('');
  const [isPrivate, setIsPrivate] = useState(false);
  const [inviteCode, setInviteCode] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);

  const fetchRooms = async () => {
    setLoading(true);
    try {
      const list = await api.listPublicRooms(token);
      setRooms(list);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchRooms();
    const interval = setInterval(fetchRooms, 8000);
    return () => clearInterval(interval);
  }, [token]);

  const handleCreateRoom = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newRoomName.trim()) return;
    setError(null);
    setCreating(true);
    try {
      const room = await api.createRoom(newRoomName.trim(), isPrivate, token);
      onSelectRoom(room);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setCreating(false);
    }
  };

  const handleJoinPrivate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!inviteCode.trim()) return;
    setError(null);
    try {
      const room = await api.joinByCode(inviteCode, token);
      onSelectRoom(room);
    } catch (err: any) {
      setError(err.message);
    }
  };

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <header className="border-b border-slate-800 bg-slate-900/70 backdrop-blur">
        <div className="max-w-5xl mx-auto px-4 py-4 flex items-center justify-between">
          <div>
            <h1 className="text-lg font-bold text-white">Salas de Whiteboard</h1>
            <p className="text-xs text-slate-400">
              Logado como <span className="text-indigo-400 font-semibold">{user.username}</span>
            </p>
          </div>
          <button
            onClick={onLogout}
            className="flex items-center gap-1.5 text-xs text-slate-400 hover:text-white px-3 py-2 rounded-lg border border-slate-800 hover:bg-slate-800 transition"
          >
            <LogOut className="w-3.5 h-3.5" />
            Sair
          </button>
        </div>
      </header>

      <main className="max-w-5xl mx-auto px-4 py-8 space-y-8">
        {error && (
          <div className="p-3 rounded-lg bg-red-500/10 border border-red-500/30 text-red-400 text-sm">
            {error}
          </div>
        )}

        <div className="grid md:grid-cols-2 gap-6">
          {/* Criar Sala */}
          <form
            onSubmit={handleCreateRoom}
            className="bg-slate-900 border border-slate-800 rounded-xl p-6 space-y-4"
          >
            <h2 className="font-semibold text-white flex items-center gap-2">
              <Plus className="w-4 h-4 text-indigo-400" />
              Criar Nova Sala (até 6 pessoas)
            </h2>
            <input
              type="text"
              required
              minLength={3}
              maxLength={50}
              value={newRoomName}
              onChange={(e) => setNewRoomName(e.target.value)}
              placeholder="Nome da sala (ex: Brainstorm UI)"
              className="w-full px-3.5 py-2.5 bg-slate-800 border border-slate-700 rounded-lg text-sm text-white focus:outline-none focus:border-indigo-500"
            />
            <div className="flex items-center justify-between">
              <label className="flex items-center gap-2 text-xs text-slate-300 cursor-pointer select-none">
                <input
                  type="checkbox"
                  checked={isPrivate}
                  onChange={(e) => setIsPrivate(e.target.checked)}
                  className="rounded bg-slate-800 border-slate-700 text-indigo-600"
                />
                {isPrivate ? (
                  <span className="flex items-center gap-1 text-amber-400">
                    <Lock className="w-3.5 h-3.5" /> Sala Privada (somente código)
                  </span>
                ) : (
                  <span className="flex items-center gap-1 text-emerald-400">
                    <Globe className="w-3.5 h-3.5" /> Sala Pública (visível no lobby)
                  </span>
                )}
              </label>

              <button
                type="submit"
                disabled={creating}
                className="px-4 py-2 bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium rounded-lg transition"
              >
                {creating ? 'Criando...' : 'Criar e Entrar'}
              </button>
            </div>
          </form>

          {/* Entrar por Código */}
          <form
            onSubmit={handleJoinPrivate}
            className="bg-slate-900 border border-slate-800 rounded-xl p-6 space-y-4 flex flex-col justify-between"
          >
            <div>
              <h2 className="font-semibold text-white flex items-center gap-2 mb-1">
                <KeyRound className="w-4 h-4 text-amber-400" />
                Entrar com Código de Convite
              </h2>
              <p className="text-xs text-slate-400 mb-4">
                Recebeu um código de um amigo? Digite abaixo para entrar direto na sala privada.
              </p>
              <input
                type="text"
                required
                maxLength={10}
                value={inviteCode}
                onChange={(e) => setInviteCode(e.target.value.toUpperCase())}
                placeholder="EX: A1B2C3"
                className="w-full px-3.5 py-2.5 bg-slate-800 border border-slate-700 rounded-lg text-sm font-mono tracking-widest uppercase text-white focus:outline-none focus:border-amber-500"
              />
            </div>
            <div className="flex justify-end">
              <button
                type="submit"
                className="px-4 py-2 bg-amber-600 hover:bg-amber-500 text-white text-sm font-medium rounded-lg flex items-center gap-1.5 transition"
              >
                Entrar na Sala
                <ArrowRight className="w-4 h-4" />
              </button>
            </div>
          </form>
        </div>

        {/* Lista de Salas Públicas */}
        <div>
          <div className="flex items-center justify-between mb-4">
            <h2 className="font-semibold text-white">Salas Públicas Abertas</h2>
            <button
              onClick={fetchRooms}
              className="flex items-center gap-1.5 text-xs text-slate-400 hover:text-white"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
              Atualizar
            </button>
          </div>

          {rooms.length === 0 && !loading ? (
            <div className="text-center py-12 bg-slate-900/50 border border-dashed border-slate-800 rounded-xl text-slate-500 text-sm">
              Nenhuma sala pública ativa no momento. Crie a primeira acima!
            </div>
          ) : (
            <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
              {rooms.map((room) => {
                const isFull = room.active_users >= room.max_users;
                return (
                  <div
                    key={room.id}
                    className="bg-slate-900 border border-slate-800 rounded-xl p-5 flex flex-col justify-between hover:border-slate-700 transition"
                  >
                    <div>
                      <div className="flex items-start justify-between gap-2 mb-2">
                        <h3 className="font-semibold text-white truncate">{room.name}</h3>
                        <span className="text-[11px] font-mono px-2 py-0.5 rounded bg-slate-800 text-slate-300">
                          #{room.invite_code}
                        </span>
                      </div>
                      <div className="flex items-center gap-1.5 text-xs text-slate-400 mb-4">
                        <Users className="w-3.5 h-3.5 text-indigo-400" />
                        <span>
                          {room.active_users} / {room.max_users} jogadores
                        </span>
                      </div>
                    </div>

                    <button
                      disabled={isFull}
                      onClick={() => onSelectRoom(room)}
                      className={`w-full py-2 rounded-lg text-xs font-semibold transition ${
                        isFull
                          ? 'bg-slate-800 text-slate-500 cursor-not-allowed'
                          : 'bg-indigo-600/20 text-indigo-300 border border-indigo-500/30 hover:bg-indigo-600 hover:text-white'
                      }`}
                    >
                      {isFull ? 'Sala Lotada (6/6)' : 'Entrar no Quadro'}
                    </button>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </main>
    </div>
  );
};
