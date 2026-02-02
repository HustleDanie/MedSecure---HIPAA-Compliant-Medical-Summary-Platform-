export default function Header() {
  return (
    <header className="bg-gradient-to-r from-medical-primary via-medical-secondary to-medical-accent text-white py-8 mb-8 shadow-lg">
      <div className="container-main">
        <h1 className="text-4xl font-bold mb-2">🏥 MedSecure</h1>
        <p className="text-lg text-gray-100">
          HIPAA-Compliant Medical Summarization Platform
        </p>
        <p className="text-sm text-gray-200 mt-2">
          Securely summarize patient documents while protecting sensitive information
        </p>
      </div>
    </header>
  );
}
