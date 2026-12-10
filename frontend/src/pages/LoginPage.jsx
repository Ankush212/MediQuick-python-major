import { useState } from 'react';
import { useForm } from 'react-hook-form';
import { useNavigate } from 'react-router-dom';
import toast from 'react-hot-toast';
import { Activity, Lock, User } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { apiErrorMessage } from '../utils/format';

export default function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [busy, setBusy] = useState(false);
  const { register, handleSubmit, formState: { errors } } = useForm();

  const onSubmit = async (values) => {
    setBusy(true);
    try {
      await login(values.username, values.password);
      toast.success('Welcome back to MediQuick');
      navigate('/');
    } catch (err) {
      toast.error(apiErrorMessage(err, 'Invalid username or password.'));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-emerald-900 via-emerald-800 to-teal-700 flex items-center justify-center p-4">
      <div className="card w-full max-w-md p-8">
        <div className="flex items-center gap-3 mb-2">
          <span className="bg-emerald-600 text-white rounded-xl p-3"><Activity size={26} /></span>
          <div>
            <h1 className="text-2xl font-bold text-slate-900">MediQuick</h1>
            <p className="text-sm text-slate-500">Pharmacy Inventory & Order Management</p>
          </div>
        </div>
        <p className="text-sm text-slate-600 mb-6">Sign in with your administrator account to continue.</p>
        <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
          <div>
            <label className="label" htmlFor="username">Username</label>
            <div className="relative">
              <User size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
              <input id="username" className="input pl-9" placeholder="admin"
                {...register('username', { required: 'Username is required' })} />
            </div>
            {errors.username && <p className="text-red-600 text-xs mt-1">{errors.username.message}</p>}
          </div>
          <div>
            <label className="label" htmlFor="password">Password</label>
            <div className="relative">
              <Lock size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
              <input id="password" type="password" className="input pl-9" placeholder="••••••••"
                {...register('password', { required: 'Password is required' })} />
            </div>
            {errors.password && <p className="text-red-600 text-xs mt-1">{errors.password.message}</p>}
          </div>
          <button type="submit" className="btn-primary w-full justify-center" disabled={busy}>
            {busy ? 'Signing in…' : 'Sign in'}
          </button>
        </form>
        <p className="text-xs text-slate-400 mt-5">
          Default seeded account comes from <code>MEDIQUICK_ADMIN_USER</code> /
          <code> MEDIQUICK_ADMIN_PASSWORD</code> environment variables (see README).
          Credentials are verified by the Django API — nothing is hardcoded in the frontend.
        </p>
      </div>
    </div>
  );
}
