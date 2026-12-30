"""Synchronous and multiprocess vectorized environments for CPU headless rollouts.

Windows-safe (uses multiprocessing 'spawn' context with module-level worker).
Auto-resets finished sub-environments while preserving terminal metrics in
info['final_info']. Pure Python + NumPy, zero external dependencies.
"""
import multiprocessing as mp
import numpy as np


class SyncVecEnv:
    """In-process vectorized wrapper over N independent PilotArenaEnv instances."""

    def __init__(self, env_fns):
        if not env_fns:
            raise ValueError("env_fns must be nonempty")
        self.envs = [fn() for fn in env_fns]
        self.num_envs = len(self.envs)
        self.observation_space = self.envs[0].observation_space
        self.action_space = self.envs[0].action_space

    def reset(self, *, seed=None):
        obs_list = []
        infos = []
        for i, env in enumerate(self.envs):
            s = None if seed is None else int(seed) + i
            obs, info = env.reset(seed=s)
            obs_list.append(obs)
            infos.append(info)
        return np.stack(obs_list, axis=0), infos

    def step(self, actions):
        if len(actions) != self.num_envs:
            raise ValueError(f"expected {self.num_envs} actions, got {len(actions)}")
        obs_list = []
        rewards = np.empty(self.num_envs, dtype=np.float32)
        terminated = np.empty(self.num_envs, dtype=bool)
        truncated = np.empty(self.num_envs, dtype=bool)
        infos = []
        for i, (env, act) in enumerate(zip(self.envs, actions)):
            obs, rew, term, trunc, info = env.step(act)
            rewards[i] = rew
            terminated[i] = term
            truncated[i] = trunc
            if term or trunc:
                final = dict(info)
                obs, reset_info = env.reset()
                reset_info["final_info"] = final
                infos.append(reset_info)
            else:
                infos.append(info)
            obs_list.append(obs)
        return np.stack(obs_list, axis=0), rewards, terminated, truncated, infos

    def close(self):
        return None

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()
        return False


def _worker_loop(remote, parent_remote, spec):
    """Top-level spawn-safe worker hosting one PilotArenaEnv."""
    parent_remote.close()
    from .env import PilotArenaEnv
    from .routes import make_course

    env_kwargs = dict(spec)
    course_seed = env_kwargs.pop("course_seed", None)
    if course_seed is not None and isinstance(env_kwargs.get("course"), str):
        env_kwargs["course"] = make_course(env_kwargs["course"], seed=int(course_seed))
    env = PilotArenaEnv(**env_kwargs)
    try:
        while True:
            cmd, payload = remote.recv()
            if cmd == "reset":
                obs, info = env.reset(seed=payload)
                remote.send((obs, info))
            elif cmd == "step":
                obs, rew, term, trunc, info = env.step(payload)
                if term or trunc:
                    final = dict(info)
                    obs, reset_info = env.reset()
                    reset_info["final_info"] = final
                    info = reset_info
                remote.send((obs, rew, term, trunc, info))
            elif cmd == "spaces":
                remote.send((env.observation_space, env.action_space))
            elif cmd == "close":
                remote.close()
                break
            else:
                raise ValueError(f"unknown worker command: {cmd!r}")
    except EOFError:
        pass


class SubprocVecEnv:
    """Multiprocess vectorized environment (spawn-safe on Windows)."""

    def __init__(self, env_specs):
        if not env_specs:
            raise ValueError("env_specs must be nonempty")
        ctx = mp.get_context("spawn")
        self.num_envs = len(env_specs)
        self._remotes = []
        self._procs = []
        self._closed = False
        try:
            for spec in env_specs:
                parent_r, child_r = ctx.Pipe()
                proc = ctx.Process(target=_worker_loop, args=(child_r, parent_r, spec), daemon=True)
                proc.start()
                child_r.close()
                self._remotes.append(parent_r)
                self._procs.append(proc)
            self._remotes[0].send(("spaces", None))
            self.observation_space, self.action_space = self._remotes[0].recv()
        except Exception:
            self.close()
            raise

    def reset(self, *, seed=None):
        if self._closed:
            raise RuntimeError("SubprocVecEnv is closed")
        for i, remote in enumerate(self._remotes):
            remote.send(("reset", None if seed is None else int(seed) + i))
        results = [remote.recv() for remote in self._remotes]
        obs = np.stack([r[0] for r in results], axis=0)
        infos = [r[1] for r in results]
        return obs, infos

    def step(self, actions):
        if self._closed:
            raise RuntimeError("SubprocVecEnv is closed")
        if len(actions) != self.num_envs:
            raise ValueError(f"expected {self.num_envs} actions, got {len(actions)}")
        for remote, act in zip(self._remotes, actions):
            remote.send(("step", act))
        results = [remote.recv() for remote in self._remotes]
        obs = np.stack([r[0] for r in results], axis=0)
        rewards = np.array([r[1] for r in results], dtype=np.float32)
        terminated = np.array([r[2] for r in results], dtype=bool)
        truncated = np.array([r[3] for r in results], dtype=bool)
        infos = [r[4] for r in results]
        return obs, rewards, terminated, truncated, infos

    def close(self):
        if self._closed:
            return
        self._closed = True
        for remote in self._remotes:
            try:
                remote.send(("close", None))
            except OSError:
                pass
            try:
                remote.close()
            except OSError:
                pass
        for proc in self._procs:
            proc.join(timeout=5.0)
            if proc.is_alive():
                proc.terminate()
                proc.join(timeout=2.0)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()
        return False
