"use client";

import { useEffect, useRef } from "react";

const vertexSource = `
attribute vec2 aPosition;
void main() {
  gl_Position = vec4(aPosition, 0.0, 1.0);
}
`;

const fragmentSource = `
#ifdef GL_FRAGMENT_PRECISION_HIGH
precision highp float;
#else
precision mediump float;
#endif

uniform vec2 uResolution;
uniform float uTime;

float bell(float distance) {
  return exp(-distance * distance);
}

float glow(vec2 point, vec2 center, vec2 radius) {
  vec2 delta = (point - center) / radius;
  return exp(-dot(delta, delta));
}

void main() {
  vec2 uv = vec2(gl_FragCoord.x, uResolution.y - gl_FragCoord.y) / uResolution;
  float aspect = uResolution.x / uResolution.y;
  vec2 cover = min(vec2(aspect / 1.5, 1.5 / aspect), 1.0);
  vec2 p = (uv - 0.5) * cover + 0.5;

  // Nearly vertical flutes curve slightly and refract the light behind them.
  float drift = 0.003 * sin(uTime * 0.45 + p.y * 3.0);
  float flute = 6.2831853 * (84.0 * (p.x - p.y * (0.035 + 0.018 * p.x) + drift)
    + 0.5 * sin(6.0 * p.x + 4.2 * p.y));
  float lens = sin(flute - 0.35);
  float rib = 0.5 + 0.5 * cos(flute);
  vec2 q = p + vec2(0.026, -0.066) * lens;

  // Extended dark-violet ribbons framed by large, deep black regions.
  float xMain = 0.39 + q.y * (0.53 + q.y * 0.035);
  float main = (q.x - xMain) / mix(0.085, 0.185, clamp(q.y, 0.0, 1.0));
  float left = (q.y - (0.44 + q.x * 1.25)) / (0.10 + q.x * 0.20);
  float lower = (q.x - (0.34 + 0.68 * (q.y - 0.65))) / 0.115;
  float leftFade = 1.0 - smoothstep(0.20, 0.48, q.x);
  float lowerFade = smoothstep(0.48, 0.86, q.y);
  float reflection = max(bell(main), max(bell(left) * leftFade, bell(lower) * lowerFade * 0.80));

  float violet = bell(main * 0.36) * 0.86;
  violet += bell(left * 0.48) * leftFade * 0.72;
  violet += bell(lower * 0.48) * lowerFade * 0.66;
  violet += glow(q, vec2(0.00, 0.42), vec2(0.24, 0.56)) * 0.62;
  violet += glow(q, vec2(0.77, -0.06), vec2(0.36, 0.26)) * 0.64;
  violet += glow(q, vec2(0.84, 0.96), vec2(0.34, 0.24)) * 0.42;
  violet *= 1.0 - 0.95 * glow(q, vec2(0.75, 0.28), vec2(0.46, 0.26));
  violet *= 1.0 - 0.94 * glow(q, vec2(0.24, 0.88), vec2(0.32, 0.28));
  violet *= 1.0 - 0.88 * glow(q, vec2(0.18, 0.16), vec2(0.28, 0.24));

  vec3 dark = vec3(0.005, 0.002, 0.012);
  vec3 purple = vec3(0.24, 0.07, 0.52);
  vec3 highlight = vec3(0.58, 0.32, 0.84);
  float ridge = smoothstep(0.50, 0.86, rib);
  float shading = mix(0.16, 1.0, ridge);
  vec3 color = mix(dark, purple, clamp(violet * shading, 0.0, 0.90));
  color = mix(color, highlight, pow(reflection, 1.9) * mix(0.40, 0.90, ridge));

  // Deepen outer edges into black while keeping the dark-purple stripes crisp.
  float vignette = 1.0 - 0.34 * smoothstep(0.18, 0.74, length(uv - vec2(0.5, 0.46)));
  gl_FragColor = vec4(color * vignette * 0.80, 1.0);
}
`;

function compileShader(gl: WebGLRenderingContext, type: number, source: string) {
  const shader = gl.createShader(type);
  if (!shader) return null;
  gl.shaderSource(shader, source);
  gl.compileShader(shader);
  if (gl.getShaderParameter(shader, gl.COMPILE_STATUS)) return shader;
  gl.deleteShader(shader);
  return null;
}

function createRenderer(gl: WebGLRenderingContext) {
  const program = gl.createProgram();
  const buffer = gl.createBuffer();
  const vertex = compileShader(gl, gl.VERTEX_SHADER, vertexSource);
  const fragment = compileShader(gl, gl.FRAGMENT_SHADER, fragmentSource);
  const dispose = () => {
    gl.deleteProgram(program);
    gl.deleteBuffer(buffer);
  };

  if (program && vertex && fragment) {
    gl.attachShader(program, vertex);
    gl.attachShader(program, fragment);
    gl.linkProgram(program);
  }
  gl.deleteShader(vertex);
  gl.deleteShader(fragment);
  if (!program || !buffer || !vertex || !fragment || !gl.getProgramParameter(program, gl.LINK_STATUS)) {
    dispose();
    return null;
  }

  gl.useProgram(program);
  gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
  // A single triangle covers the viewport without a diagonal seam.
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
  const position = gl.getAttribLocation(program, "aPosition");
  gl.enableVertexAttribArray(position);
  gl.vertexAttribPointer(position, 2, gl.FLOAT, false, 0, 0);
  const resolution = gl.getUniformLocation(program, "uResolution");
  const time = gl.getUniformLocation(program, "uTime");

  return {
    dispose,
    draw(width: number, height: number, seconds: number) {
      gl.viewport(0, 0, width, height);
      gl.uniform2f(resolution, width, height);
      gl.uniform1f(time, seconds);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
    },
  };
}

export function SilkWaveBackground() {
  const canvasRef = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const gl = canvas.getContext("webgl", {
      alpha: false,
      antialias: false,
      depth: false,
      powerPreference: "low-power",
    });
    if (!gl) return;

    let renderer = createRenderer(gl);

    function draw() {
      if (!canvas || !renderer) return;
      const { clientWidth, clientHeight } = canvas;
      if (clientWidth === 0 || clientHeight === 0) return;
      // Match Retina pixel density and bound fill cost on larger displays.
      const scale = Math.min(window.devicePixelRatio, 2, Math.sqrt(8_300_000 / (clientWidth * clientHeight)));
      const width = Math.max(1, Math.round(clientWidth * scale));
      const height = Math.max(1, Math.round(clientHeight * scale));
      if (canvas.width !== width) canvas.width = width;
      if (canvas.height !== height) canvas.height = height;
      renderer.draw(width, height, 0);
      canvas.style.visibility = "visible";
    }

    function onContextLost(event: Event) {
      event.preventDefault();
      renderer = null;
      if (canvas) canvas.style.visibility = "hidden";
    }

    function onContextRestored() {
      if (!gl) return;
      renderer = createRenderer(gl);
      draw();
    }

    const resizeObserver = new ResizeObserver(draw);
    resizeObserver.observe(canvas);
    canvas.addEventListener("webglcontextlost", onContextLost);
    canvas.addEventListener("webglcontextrestored", onContextRestored);
    draw();

    return () => {
      resizeObserver.disconnect();
      canvas.removeEventListener("webglcontextlost", onContextLost);
      canvas.removeEventListener("webglcontextrestored", onContextRestored);
      canvas.style.visibility = "hidden";
      renderer?.dispose();
    };
  }, []);

  return (
    <div aria-hidden="true" className="troy-silk-background pointer-events-none fixed inset-0 overflow-hidden">
      <canvas ref={canvasRef} className="invisible absolute inset-0 size-full" />
    </div>
  );
}
