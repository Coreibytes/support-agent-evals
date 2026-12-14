FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN pytest -q && python -m evals.run_evals
ENV SUPPORT_AGENT_RUNTIME_DIR=/data
VOLUME ["/data"]
ENTRYPOINT ["python", "-m", "support_agent.cli"]
CMD ["chat", "Where is my order 1002? jane@example.com"]
