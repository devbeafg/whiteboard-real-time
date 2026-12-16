import React, { useEffect, useRef, useState } from 'react';
import { ArrowLeft, Copy, Check, Trash2, Users, MousePointer2 } from 'lucide-react';
import { WS_URL } from '../services/api';
import { CursorPosition, Room, RoomParticipant, StrokePayload, User } from '../types';

interface WhiteboardRoomProps {
  room: Room;
  token: string;
  user: User;
  onLeave: () => void;
}

const BRUSH_COLORS = ['#1E293B', '#EF4444', '#3B82F6', '#10B981', '#F59E0B', '#8B5CF6'];
const BRUSH_SIZES = [2, 5, 10];

export const WhiteboardRoom: React.FC<WhiteboardRoomProps> = ({
  room,
  token,
  user,
  onLeave
}) => {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const wsRef = useRef<WebSocket | null>(null);
  const isDrawingRef = useRef(false);
  const lastPosRef = useRef<{ x: number; y: number } | null>(null);
  const lastCursorSentRef = useRef<number>(0);

  const [participants, setParticipants] = useState<RoomParticipant[]>([]);
  const [cursors, setCursors] = useState<Record<string, CursorPosition>>({});
  const [brushColor, setBrushColor] = useState('#1E293B');
  const [brushSize, setBrushSize] = useState(5);
  const [copied, setCopied] = useState(false);
  const [wsError, setWsError] = useState<string | null>(null);

  const drawSegment = (x0: number, y0: number, x1: number, y1: number, color: string, size: number) => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    ctx.beginPath();
    ctx.strokeStyle = color;
    ctx.lineWidth = size;
    ctx.lineCap = 'round';
    ctx.lineJoin = 'round';
    ctx.moveTo(x0, y0);
    ctx.lineTo(x1, y1);
    ctx.stroke();
    ctx.closePath();
  };

  const clearLocalCanvas = () => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    ctx.clearRect(0, 0, canvas.width, canvas.height);
  };

  useEffect(() => {
    const socket = new WebSocket(`${WS_URL}/ws/${room.id}?token=${token}`);
    wsRef.current = socket;

    socket.onmessage = (event) => {
      const msg = JSON.parse(event.data);

      if (msg.type === 'error') {
        setWsError(msg.detail || 'Erro na sala');
        return;
      }

      if (msg.type === 'room_init') {
        setParticipants(msg.users || []);
        if (msg.self?.color) {
          setBrushColor(msg.self.color);
        }
        clearLocalCanvas();
        (msg.history || []).forEach((s: StrokePayload) => {
          drawSegment(s.x0, s.y0, s.x1, s.y1, s.color, s.size);
        });
      } else if (msg.type === 'user_joined' || msg.type === 'user_left') {
        setParticipants(msg.users || []);
        if (msg.type === 'user_left' && msg.user_id) {
          setCursors((prev) => {
            const next = { ...prev };
            delete next[msg.user_id];
            return next;
          });
        }
      } else if (msg.type === 'draw') {
        drawSegment(msg.x0, msg.y0, msg.x1, msg.y1, msg.color, msg.size);
      } else if (msg.type === 'cursor_move') {
        setCursors((prev) => {
          const participant = participants.find((p) => p.user_id === msg.user_id);
          return {
            ...prev,
            [msg.user_id]: {
              user_id: msg.user_id,
              username: msg.username,
              color: participant?.color || '#6366F1',
              x: msg.x,
              y: msg.y
            }
          };
        });
      } else if (msg.type === 'clear') {
        clearLocalCanvas();
      }
    };

    socket.onclose = () => {
      // Conexão encerrada
    };

    return () => {
      socket.close();
    };
  }, [room.id, token]);

  const getCoords = (e: React.PointerEvent<HTMLCanvasElement>) => {
    const canvas = canvasRef.current!;
    const rect = canvas.getBoundingClientRect();
    const scaleX = canvas.width / rect.width;
    const scaleY = canvas.height / rect.height;
    return {
      x: (e.clientX - rect.left) * scaleX,
      y: (e.clientY - rect.top) * scaleY
    };
  };

  const handlePointerDown = (e: React.PointerEvent<HTMLCanvasElement>) => {
    isDrawingRef.current = true;
    lastPosRef.current = getCoords(e);
  };

  const handlePointerMove = (e: React.PointerEvent<HTMLCanvasElement>) => {
    const pos = getCoords(e);

    // Throttle de cursor a cada 35ms
    const now = Date.now();
    if (now - lastCursorSentRef.current > 35 && wsRef.current?.readyState === WebSocket.OPEN) {
      lastCursorSentRef.current = now;
      wsRef.current.send(
        JSON.stringify({
          type: 'cursor_move',
          x: Math.round(pos.x),
          y: Math.round(pos.y)
        })
      );
    }

    if (!isDrawingRef.current || !lastPosRef.current) return;

    const { x: x0, y: y0 } = lastPosRef.current;
    const { x: x1, y: y1 } = pos;

    // 1. Renderização otimista local
    drawSegment(x0, y0, x1, y1, brushColor, brushSize);

    // 2. Transmissão em tempo real
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(
        JSON.stringify({
          type: 'draw',
          x0: Math.round(x0),
          y0: Math.round(y0),
          x1: Math.round(x1),
          y1: Math.round(y1),
          color: brushColor,
          size: brushSize
        })
      );
    }

    lastPosRef.current = pos;
  };

  const handlePointerUp = () => {
    isDrawingRef.current = false;
    lastPosRef.current = null;
  };

  const handleClearBoard = () => {
    clearLocalCanvas();
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ type: 'clear' }));
    }
  };

  const copyInviteCode = () => {
    navigator.clipboard.writeText(room.invite_code);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  if (wsError) {
    return (
      <div className="min-h-screen flex flex-col items-center justify-center bg-slate-950 text-white p-4">
        <p className="text-red-400 mb-4">{wsError}</p>
        <button
          onClick={onLeave}
          className="px-4 py-2 bg-indigo-600 rounded-lg text-sm font-medium"
        >
          Voltar para o Lobby
        </button>
      </div>
    );
  }

  return (
    <div className="h-screen flex flex-col bg-slate-950 overflow-hidden select-none">
      {/* Barra Superior */}
      <header className="h-14 bg-slate-900 border-b border-slate-800 px-4 flex items-center justify-between shrink-0">
        <div className="flex items-center gap-3">
          <button
            onClick={onLeave}
            className="p-2 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800 transition"
            title="Sair da sala"
          >
            <ArrowLeft className="w-4 h-4" />
          </button>
          <div>
            <h1 className="text-sm font-bold text-white leading-tight">{room.name}</h1>
            <button
              onClick={copyInviteCode}
              className="flex items-center gap-1 text-[11px] font-mono text-indigo-400 hover:text-indigo-300"
            >
              Código: {room.invite_code}
              {copied ? <Check className="w-3 h-3 text-emerald-400" /> : <Copy className="w-3 h-3" />}
            </button>
          </div>
        </div>

        {/* Ferramentas de Desenho */}
        <div className="flex items-center gap-4 bg-slate-800/80 px-3 py-1.5 rounded-xl border border-slate-700">
          <div className="flex items-center gap-1.5">
            {BRUSH_COLORS.map((c) => (
              <button
                key={c}
                onClick={() => setBrushColor(c)}
                style={{ backgroundColor: c }}
                className={`w-5 h-5 rounded-full transition transform ${
                  brushColor === c ? 'scale-125 ring-2 ring-white' : 'opacity-80 hover:opacity-100'
                }`}
              />
            ))}
          </div>

          <div className="h-4 w-px bg-slate-700" />

          <div className="flex items-center gap-1.5">
            {BRUSH_SIZES.map((s) => (
              <button
                key={s}
                onClick={() => setBrushSize(s)}
                className={`px-2 py-0.5 rounded text-xs font-medium ${
                  brushSize === s ? 'bg-indigo-600 text-white' : 'text-slate-400 hover:text-white'
                }`}
              >
                {s}px
              </button>
            ))}
          </div>

          <div className="h-4 w-px bg-slate-700" />

          <button
            onClick={handleClearBoard}
            className="flex items-center gap-1 text-xs text-red-400 hover:text-red-300 px-2 py-1 rounded hover:bg-red-500/10 transition"
            title="Limpar quadro para todos"
          >
            <Trash2 className="w-3.5 h-3.5" />
            Limpar
          </button>
        </div>

        {/* Jogadores Conectados (máx 6) */}
        <div className="flex items-center gap-2">
          <Users className="w-4 h-4 text-slate-400" />
          <div className="flex -space-x-1.5">
            {participants.map((p) => (
              <div
                key={p.user_id}
                title={`${p.username}${p.user_id === user.id ? ' (Você)' : ''}`}
                style={{ backgroundColor: p.color }}
                className="w-7 h-7 rounded-full flex items-center justify-center text-xs font-bold text-white ring-2 ring-slate-900"
              >
                {p.username.slice(0, 2).toUpperCase()}
              </div>
            ))}
          </div>
          <span className="text-xs text-slate-400 font-mono">{participants.length}/6</span>
        </div>
      </header>

      {/* Área do Canvas */}
      <main className="flex-1 flex items-center justify-center p-4 bg-slate-950 overflow-auto">
        <div className="relative bg-white rounded-xl shadow-2xl overflow-hidden border border-slate-800">
          <canvas
            ref={canvasRef}
            width={1200}
            height={720}
            onPointerDown={handlePointerDown}
            onPointerMove={handlePointerMove}
            onPointerUp={handlePointerUp}
            onPointerLeave={handlePointerUp}
            className="block cursor-crosshair touch-none max-w-full max-h-[calc(100vh-6.5rem)]"
          />

          {/* Cursores Multiplayer ao Vivo */}
          {Object.values(cursors).map((cursor) => (
            <div
              key={cursor.user_id}
              style={{
                transform: `translate(${(cursor.x / 1200) * 100}%, ${(cursor.y / 720) * 100}%)`,
                left: `${(cursor.x / 1200) * 100}%`,
                top: `${(cursor.y / 720) * 100}%`
              }}
              className="pointer-events-none absolute -translate-x-1 -translate-y-1 transition-all duration-75"
            >
              <MousePointer2
                className="w-4 h-4 fill-current"
                style={{ color: cursor.color }}
              />
              <span
                style={{ backgroundColor: cursor.color }}
                className="ml-3 -mt-1 px-1.5 py-0.5 rounded text-[10px] font-semibold text-white shadow whitespace-nowrap block"
              >
                {cursor.username}
              </span>
            </div>
          ))}
        </div>
      </main>
    </div>
  );
};
