export default function LoadingSpinner() {
  return (
    <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
      <div className="bg-white rounded-lg p-8 text-center">
        <div className="inline-block animate-spin rounded-full h-12 w-12 border-4 border-gray-300 border-t-blue-600 mb-4"></div>
        <h2 className="text-xl font-bold text-gray-800 mb-2">Processing Document</h2>
        <p className="text-gray-600">
          Masking PII, extracting entities, and generating summary...
        </p>
      </div>
    </div>
  );
}
