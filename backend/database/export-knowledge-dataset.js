import dotenv from "dotenv";
import { exportEligibleKnowledgeDataset } from "../services/knowledgeDataset.js";
dotenv.config();
try {
 const result=await exportEligibleKnowledgeDataset();
 console.log(JSON.stringify({datasetId:result.datasetId,sha256:result.sha256,exampleCount:result.exampleCount,directory:result.directory},null,2));
} catch(error) { console.error(`Knowledge dataset export stopped: ${error.message}`);process.exitCode=1; }
