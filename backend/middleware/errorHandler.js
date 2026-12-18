export default function errorHandler(error, req, res, next) {
  console.error("[server] Request failed:", error.message);

  if (res.headersSent) {
    return next(error);
  }

  return res.status(error.status || 500).json({
    success: false,
    error: "INTERNAL_SERVER_ERROR",
    message: "An unexpected server error occurred."
  });
}
