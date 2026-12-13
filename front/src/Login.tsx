import {type SubmitEvent, useState} from "react";
import {Link, type Location, useLocation, useNavigate} from "react-router";
import {setToken} from "./auth.ts";

type LoginResponse = {
    access_token: string;
};

type LocationState = {
    from?: Location;
    notice?: string; // mensaje que deja Register o ResetPassword al redirigir
} | null;

export default function Login() {
    const navigate = useNavigate();
    const location = useLocation();
    const state = location.state as LocationState;
    const from = state?.from?.pathname ?? "/";

    const [error, setError] = useState("");
    const [loading, setLoading] = useState(false);

    async function handleSubmit(e: SubmitEvent<HTMLFormElement>) {
        e.preventDefault();
        setError("");
        setLoading(true);

        const form = new FormData(e.target);

        try {
            const res = await fetch("/api/v1/users/token", {
                method: "POST",
                body: new URLSearchParams({
                    username: String(form.get("email")),
                    password: String(form.get("password")),
                }),
            });

            if (!res.ok) {
                let error = await res.text();
                if (res.status === 403) {
                    const {detail} = JSON.parse(error);
                    error = detail;
                }
                throw new Error(error);
            }

            const {access_token}: LoginResponse = await res.json();
            setToken(access_token);
            navigate(from, {replace: true});
        } catch (err) {
            setError(err instanceof Error ? err.message : "Something went wrong");
        } finally {
            setLoading(false);
        }
    }

    return (
        <div className="min-h-screen flex items-center justify-center bg-base-200 p-4">
            <div className="card w-full max-w-sm bg-base-100 shadow-xl">
                <form onSubmit={handleSubmit} className="card-body">
                    <h1 className="card-title text-2xl justify-center mb-2">Sign in</h1>


                    {state?.notice && !error && (
                        <div role="alert" className="alert alert-success alert-soft">
                            <span>{state.notice}</span>
                        </div>
                    )}

                    <div role="alert" className={`alert alert-error alert-soft ${error ? "" : "invisible"}`}>
                        <span>{error}</span>
                    </div>


                    <fieldset className="fieldset mb-6">
                        <label className="label" htmlFor="email">Email</label>
                        <input
                            id="email"
                            name="email"
                            type="email"
                            className="input validator w-full"
                            placeholder="you@example.com"
                            required
                        />
                        <p className="validator-hint hidden">Enter a valid email address</p>

                        <label className="label" htmlFor="password">Password</label>
                        <input
                            id="password"
                            name="password"
                            type="password"
                            className="input validator w-full"
                            required
                        />
                        <p className="validator-hint hidden">At least 6 characters</p>
                        <Link to="/forgot-password" className="link link-hover text-xs justify-self-end">
                            Forgot password?
                        </Link>
                    </fieldset>

                    <button className="btn btn-primary w-full mt-4" disabled={loading}>
                        {loading && <span className="loading loading-spinner"></span>}
                        Sign in
                    </button>

                    <p className="text-sm text-center mt-2">
                        No account? <Link to="/register" className="link">Create one</Link>
                    </p>
                </form>
            </div>
        </div>
    );
}