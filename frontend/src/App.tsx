import { Navigate, Route, Routes } from "react-router-dom";
import { LandingPage } from "@/pages/LandingPage/LandingPage";
import { ModeSelection } from "@/pages/ModeSelection/ModeSelection";
import { Recognition } from "@/pages/Recognition/Recognition";
import { TextToSign } from "@/pages/TextToSign/TextToSign";

/**
 * Recognition and text conversion use separate pages and session lifecycles.
 */
function App() {
  return (
    <Routes>
      <Route path="/" element={<LandingPage />} />
      <Route path="/select-mode" element={<ModeSelection />} />
      <Route path="/recognition/:mode" element={<Recognition />} />
      <Route path="/text-to-sign" element={<TextToSign />} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

export default App;
