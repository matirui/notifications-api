import {type SubmitEvent, useState} from "react";
import {Link, useNavigate, useSearchParams} from "react-router";
import {resetPassword} from "./api.ts";

// Se llega desde el link del mail: /reset-password?token=...
export default function ResetPassword() {
    const navigate = useNavigate();
    const [params] = useSearchParams();
    const token = params.get("token");
    const [error, setError] = useState("");
    const [loading, setLoading] = useState(false);

    async function handleSubmit(e: SubmitEvent<HTMLFormElement>) {
        e.preventDefault();
        const form = new FormData(e.target);
        const password = String(form.get("password"));

        if (password !== form.get("confirm")) {
            setError("Passwords don't match");
            return;
        }

        setError("");
        setLoading(true);
        try {
            const res = await resetPassword(token!, password);
            navigate("/login", {replace: true, state: {notice: res.message}});
        } catch (err) {
            setError(err instanceof Error ? err.message : "Something went wrong");
        } finally {
            setLoading(false);
        }
    }

    return (
        <div className="min-h-screen flex items-center justify-center bg-base-200 p-4">
            <div className="card w-full max-w-sm bg-base-100 shadow-xl">
                {token ? (
                    <form onSubmit={handleSubmit} className="card-body">
                        <h1 className="card-title text-2xl justify-center mb-2">New password</h1>

                        {error && (
                            <div role="alert" className="alert alert-error alert-soft">
                                <span>{error}</span>
                            </div>
                        )}

                        <fieldset className="fieldset">
                            <label className="label" htmlFor="password">New password</label>
                            <input id="password" name="password" type="password"
                                   className="input validator w-full"
                                   minLength={8} autoComplete="new-password" required/>
                            <p className="validator-hint hidden">At least 8 characters</p>

                            <label className="label" htmlFor="confirm">Confirm password</label>
                            <input id="confirm" name="confirm" type="password" className="input w-full"
                                   autoComplete="new-password" required/>
                        </fieldset>

                        <button className="btn btn-primary w-full mt-4" disabled={loading}>
                            {loading && <span className="loading loading-spinner"></span>}
                            Change password
                        </button>

                        <p className="text-sm text-center mt-2">
                            Link expired? <Link to="/forgot-password" className="link">Request a new one</Link>
                        </p>
                    </form>
                ) : (
                    <div className="card-body items-center text-center">
                        <h1 className="card-title text-2xl">Invalid link</h1>
                        <p className="text-sm">This reset link is missing its token.</p>
                        <Link to="/forgot-password" className="btn btn-primary mt-2">Request a new link</Link>
                    </div>
                )}
            </div>
        </div>
    );
}
