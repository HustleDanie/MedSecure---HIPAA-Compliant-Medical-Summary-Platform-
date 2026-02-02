import { useState } from 'react';
import Head from 'next/head';
import Header from '../components/Header';
import FileUpload from '../components/FileUpload';
import ResultsDisplay from '../components/ResultsDisplay';
import LoadingSpinner from '../components/LoadingSpinner';
import { submitDocument, uploadFile } from '../lib/api';

export default function Home() {
  const [result, setResult] = useState(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState('');

  // Handle text submission
  const handleUpload = async (fileContent) => {
    setIsLoading(true);
    setError('');
    
    try {
      const data = await submitDocument(fileContent);
      setResult(data);
    } catch (err) {
      setError(
        typeof err === 'string' 
          ? err 
          : err.detail || 'Failed to process document. Please check the API connection.'
      );
    } finally {
      setIsLoading(false);
    }
  };

  // Handle file upload (PDF, DOCX)
  const handleFileUpload = async (file) => {
    setIsLoading(true);
    setError('');
    
    try {
      const data = await uploadFile(file);
      setResult(data);
    } catch (err) {
      setError(
        typeof err === 'string' 
          ? err 
          : err.detail || 'Failed to upload and process file. Please check the API connection.'
      );
    } finally {
      setIsLoading(false);
    }
  };

  const handleReset = () => {
    setResult(null);
    setError('');
  };

  return (
    <>
      <Head>
        <title>MedSecure - Medical Document Summarizer</title>
        <meta name="description" content="HIPAA-compliant medical document summarization" />
        <meta name="viewport" content="width=device-width, initial-scale=1" />
      </Head>

      <Header />

      <main className="container-main pb-12">
        {error && (
          <div className="mb-6 p-4 bg-red-100 border-l-4 border-red-500 text-red-700 rounded-lg">
            <h3 className="font-bold mb-1">❌ Error</h3>
            <p>{error}</p>
            {error.includes('API') && (
              <p className="text-sm mt-2">
                💡 Make sure the FastAPI backend is running: <code className="bg-red-50 px-2 py-1 rounded">uvicorn app.main:app --reload</code>
              </p>
            )}
          </div>
        )}

        {!result ? (
          <FileUpload 
            onUpload={handleUpload} 
            onFileUpload={handleFileUpload}
            isLoading={isLoading} 
          />
        ) : (
          <div>
            <ResultsDisplay result={result} />
            <div className="mt-6 flex gap-3">
              <button
                onClick={handleReset}
                className="flex-1 btn-primary py-3 font-bold text-lg"
              >
                📄 Summarize Another Document
              </button>
            </div>
          </div>
        )}

        {isLoading && <LoadingSpinner />}

        {/* Info Section */}
        <div className="mt-12 grid grid-cols-1 md:grid-cols-3 gap-6">
          <div className="card">
            <h3 className="text-lg font-bold mb-2 text-gray-800">🔒 Privacy First</h3>
            <p className="text-gray-600 text-sm">
              All PII is automatically masked. Names, emails, phone numbers, and IDs are removed.
            </p>
          </div>
          <div className="card">
            <h3 className="text-lg font-bold mb-2 text-gray-800">🧠 AI-Powered</h3>
            <p className="text-gray-600 text-sm">
              Advanced NLP extracts medical entities and generates accurate summaries.
            </p>
          </div>
          <div className="card">
            <h3 className="text-lg font-bold mb-2 text-gray-800">✅ Verified</h3>
            <p className="text-gray-600 text-sm">
              Built-in verification prevents hallucinations and ensures summary accuracy.
            </p>
          </div>
        </div>
      </main>

      <footer className="bg-gray-800 text-white py-6 mt-12">
        <div className="container-main text-center text-sm">
          <p>🏥 MedSecure - HIPAA-Compliant Medical Summarization Platform</p>
          <p className="text-gray-400 mt-2">Backend: FastAPI | Frontend: Next.js | DB: MongoDB</p>
        </div>
      </footer>
    </>
  );
}
