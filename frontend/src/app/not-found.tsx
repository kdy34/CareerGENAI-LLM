import Link from "next/link";

export default function NotFound() {
  return (
    <div className="mx-auto max-w-xl px-5 py-16">
      <h1 className="text-2xl font-bold">Page not found</h1>
      <p className="mt-2 text-ink-soft">The page you&apos;re looking for doesn&apos;t exist.</p>
      <Link href="/" className="btn-quiet mt-5">
        Go to the home page
      </Link>
    </div>
  );
}
