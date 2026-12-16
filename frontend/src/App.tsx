import { useEffect, useState } from 'react';
import { AuthScreen } from './components/AuthScreen';
import { LobbyScreen } from './components/LobbyScreen';
import { WhiteboardRoom } from './components/WhiteboardRoom';
import { api } from './services/api';
import { AuthResponse, Room, User } from './types';

export function App() {
  const [token, setToken] = useState<string | null>(() => localStorage.getItem('wb_token'));
  const [user, setUser] = useState<User | null>(null);
  const [activeRoom, setActiveRoom] = useState<Room | null>(null);
  const [checkingSession, setCheckingSession] = useState(true);

  useEffect(() => {
    if (!token) {
      setCheckingSession(false);
      return;
    }

    api
      .me(token)
      .then((u) => setUser(u))
      .catch(() => {
        localStorage.removeItem('wb_token');
        setToken(null);
      })
      .finally(() => setCheckingSession(false));
  }, [token]);

  const handleAuthSuccess = (auth: AuthResponse) => {
    localStorage.setItem('wb_token', auth.access_token);
    setToken(auth.access_token);
    setUser(auth.user);
  };

  const handleLogout = () => {
    localStorage.removeItem('wb_token');
    setToken(null);
    setUser(null);
    setActiveRoom(null);
  };

  if (checkingSession) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-950 text-slate-400 text-sm">
        Carregando sessão...
      </div>
    );
  }

  if (!token || !user) {
    return <AuthScreen onSuccess={handleAuthSuccess} />;
  }

  if (activeRoom) {
    return (
      <WhiteboardRoom
        room={activeRoom}
        token={token}
        user={user}
        onLeave={() => setActiveRoom(null)}
      />
    );
  }

  return (
    <LobbyScreen
      token={token}
      user={user}
      onSelectRoom={(room) => setActiveRoom(room)}
      onLogout={handleLogout}
    />
  );
}

export default App;
