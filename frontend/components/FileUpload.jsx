import { useState } from 'react';

export default function FileUpload({ onUpload, onFileUpload, isLoading }) {
  const [fileName, setFileName] = useState('');
  const [fileContent, setFileContent] = useState('');
  const [selectedFile, setSelectedFile] = useState(null);
  const [error, setError] = useState('');
  const [uploadMode, setUploadMode] = useState('text'); // 'file' or 'text'

  const handleFileChange = (e) => {
    const file = e.target.files[0];
    if (!file) return;

    setFileName(file.name);
    setError('');
    
    const fileExt = file.name.toLowerCase().split('.').pop();
    
    // For PDF and DOCX, we'll send the file directly to the backend
    if (fileExt === 'pdf' || fileExt === 'docx' || fileExt === 'doc') {
      setSelectedFile(file);
      setFileContent(''); // Clear text content
      setUploadMode('file');
    } else if (fileExt === 'txt') {
      // For text files, read as text
      const reader = new FileReader();
      reader.onload = (event) => {
        try {
          setFileContent(event.target.result);
          setSelectedFile(null);
          setUploadMode('text');
        } catch (err) {
          setError('Failed to read file');
        }
      };
      reader.readAsText(file);
    } else {
      setError('Unsupported file format. Please upload PDF, DOCX, or TXT files.');
      setSelectedFile(null);
      setFileContent('');
    }
  };

  const handleTextChange = (e) => {
    setFileContent(e.target.value);
    setFileName('');
    setSelectedFile(null);
    setUploadMode('text');
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    
    if (uploadMode === 'file' && selectedFile) {
      // Upload file directly
      if (onFileUpload) {
        onFileUpload(selectedFile);
      }
    } else if (fileContent.trim()) {
      // Send text content
      onUpload(fileContent);
    } else {
      setError('Please upload a file or enter text');
    }
  };

  const canSubmit = (uploadMode === 'file' && selectedFile) || (uploadMode === 'text' && fileContent.trim());

  return (
    <div className="card mb-6">
      <h2 className="text-2xl font-bold mb-4 text-gray-800">📄 Upload Medical Document</h2>
      
      <form onSubmit={handleSubmit}>
        <div className="mb-4">
          <label className="block text-gray-700 font-bold mb-2">
            Upload Document (PDF, DOCX, or TXT)
          </label>
          <input
            type="file"
            accept=".pdf,.docx,.doc,.txt"
            onChange={handleFileChange}
            disabled={isLoading}
            className="block w-full px-4 py-2 border-2 border-dashed border-gray-300 rounded-lg cursor-pointer hover:border-blue-500 transition"
          />
          {fileName && (
            <p className="text-sm text-green-600 mt-2">
              ✓ File selected: {fileName}
              {selectedFile && <span className="text-blue-600 ml-2">(PDF/DOCX - will be processed on server)</span>}
            </p>
          )}
        </div>

        <div className="mb-4">
          <label className="block text-gray-700 font-bold mb-2">
            Or paste medical document text:
          </label>
          <textarea
            rows={6}
            value={fileContent}
            onChange={handleTextChange}
            disabled={isLoading}
            placeholder="Paste your medical document text here...

Example:
Patient John Doe, DOB 01/15/1980, SSN 123-45-6789.
Chief complaint: Chest pain and shortness of breath.
History: Diabetes Type 2, Hypertension..."
            className="w-full px-4 py-3 border-2 border-gray-300 rounded-lg focus:border-blue-500 focus:outline-none transition"
          />
        </div>

        {error && (
          <div className="mb-4 p-3 bg-red-100 border-l-4 border-red-500 text-red-700">
            {error}
          </div>
        )}

        <button
          type="submit"
          disabled={isLoading || !canSubmit}
          className={`w-full btn-primary py-3 font-bold text-lg ${
            isLoading || !canSubmit ? 'opacity-50 cursor-not-allowed' : ''
          }`}
        >
          {isLoading ? '⏳ Processing...' : '🚀 Summarize'}
        </button>
      </form>

      <div className="mt-4 p-3 bg-blue-50 border-l-4 border-blue-400 text-blue-700 text-sm">
        <p>💡 <strong>Supported formats:</strong></p>
        <ul className="mt-2 list-disc list-inside space-y-1">
          <li><strong>PDF</strong> - Medical reports, discharge summaries</li>
          <li><strong>DOCX</strong> - Word documents with clinical notes</li>
          <li><strong>TXT</strong> - Plain text documents</li>
        </ul>
        <p className="mt-3">The system will:</p>
        <ul className="mt-1 list-disc list-inside space-y-1">
          <li>Mask all personally identifiable information (PII)</li>
          <li>Extract medical entities (conditions, medications, procedures)</li>
          <li>Generate a concise summary</li>
          <li>Verify for hallucinations</li>
        </ul>
      </div>
    </div>
  );
}
