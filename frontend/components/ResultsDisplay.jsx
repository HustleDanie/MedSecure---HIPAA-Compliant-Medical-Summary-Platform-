export default function ResultsDisplay({ result, isLoading }) {
  if (!result) return null;

  return (
    <div className="space-y-4">
      {/* Verification Status */}
      <div className="card">
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-2xl font-bold text-gray-800">✅ Processing Complete</h2>
          {result.verified ? (
            <span className="bg-green-100 text-green-800 px-4 py-2 rounded-full font-bold text-sm">
              ✓ Verified
            </span>
          ) : (
            <span className="bg-yellow-100 text-yellow-800 px-4 py-2 rounded-full font-bold text-sm">
              ⚠ Review Needed
            </span>
          )}
        </div>
        <p className="text-gray-600">
          Summary ID: <span className="font-mono text-sm bg-gray-100 px-2 py-1 rounded">{result.summary_id}</span>
        </p>
      </div>

      {/* Masked Document */}
      <div className="card">
        <h3 className="text-xl font-bold mb-3 text-gray-800">🔐 Masked Document (PII Hidden)</h3>
        <div className="bg-gray-50 p-4 rounded-lg border-l-4 border-orange-400">
          <p className="text-gray-700 whitespace-pre-wrap leading-relaxed">
            {result.masked_text}
          </p>
        </div>
        <p className="text-xs text-gray-500 mt-2">
          All personally identifiable information has been replaced with tags like [SSN], [EMAIL], [PHONE]
        </p>
      </div>

      {/* Generated Summary */}
      <div className="card">
        <h3 className="text-xl font-bold mb-3 text-gray-800">📋 Generated Summary</h3>
        <div className="bg-blue-50 p-4 rounded-lg border-l-4 border-blue-400">
          <p className="text-gray-800 leading-relaxed">
            {result.summary}
          </p>
        </div>
      </div>

      {/* Extracted Entities */}
      {result.entities && result.entities.length > 0 && (
        <div className="card">
          <h3 className="text-xl font-bold mb-3 text-gray-800">🏷️ Extracted Medical Entities</h3>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
            {result.entities.map((entity, index) => (
              <div key={index} className="bg-purple-50 p-3 rounded-lg border-l-4 border-purple-400">
                <p className="text-sm font-semibold text-purple-900">{entity.label}</p>
                <p className="text-gray-700">{entity.text}</p>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Quality Metrics */}
      <div className="card">
        <h3 className="text-lg font-bold mb-3 text-gray-800">📊 Quality Metrics</h3>
        <div className="grid grid-cols-2 gap-4">
          <div className="bg-gradient-to-br from-green-50 to-green-100 p-4 rounded-lg">
            <p className="text-sm text-gray-600">Verification Status</p>
            <p className="text-2xl font-bold text-green-600">
              {result.verified ? 'Passed ✓' : 'Review ⚠'}
            </p>
          </div>
          <div className="bg-gradient-to-br from-purple-50 to-purple-100 p-4 rounded-lg">
            <p className="text-sm text-gray-600">Entities Detected</p>
            <p className="text-2xl font-bold text-purple-600">
              {result.entities?.length || 0}
            </p>
          </div>
        </div>
      </div>

      <div className="p-3 bg-green-50 border-l-4 border-green-400 text-green-700 text-sm">
        <p>✓ Document successfully processed and summarized while protecting patient privacy.</p>
      </div>
    </div>
  );
}
