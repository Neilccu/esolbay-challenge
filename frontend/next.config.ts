import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Permitimos explícitamente 127.0.0.1 para que el servidor de desarrollo 
  // no bloquee los WebSockets de React (HMR) y permita la hidratación del estado.
  allowedDevOrigins: ["127.0.0.1", "localhost"],
};

export default nextConfig;
