
import express from "express";
import cors from "cors";
import dotenv from "dotenv";

dotenv.config();

const app = express();
const PORT = process.env.PORT || 3000;

app.use(cors());
app.use(express.json());

app.get("/", (req, res) => {
  res.json({
    name: "LoeChat AI",
    status: "online",
    message: "Welcome to LoeChat AI"
  });
});

app.get("/api/health", (req, res) => {
  res.json({
    success: true,
    service: "LoeChat AI Backend",
    status: "healthy"
  });
});

app.listen(PORT, "0.0.0.0", () => {
  console.log(`LoeChat AI running on port ${PORT}`);
});
