-- AI Agent Management System Database Schema
-- PostgreSQL 15+

-- Enable UUID extension
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- ============================================
-- AGENTS TABLE
-- ============================================

CREATE TABLE IF NOT EXISTS agents (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name VARCHAR(255) NOT NULL,
    template_name VARCHAR(255) NOT NULL,
    status VARCHAR(50) NOT NULL DEFAULT 'idle',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    last_active_at TIMESTAMP WITH TIME ZONE,
    config JSONB NOT NULL DEFAULT '{}',
    metadata JSONB DEFAULT '{}',
    
    CONSTRAINT agents_status_check CHECK (status IN ('idle', 'busy', 'paused', 'stopped', 'error'))
);

CREATE INDEX idx_agents_template_name ON agents(template_name);
CREATE INDEX idx_agents_status ON agents(status);
CREATE INDEX idx_agents_created_at ON agents(created_at DESC);

-- ============================================
-- TASKS TABLE
-- ============================================

CREATE TABLE IF NOT EXISTS tasks (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    agent_id UUID REFERENCES agents(id) ON DELETE SET NULL,
    parent_task_id UUID REFERENCES tasks(id) ON DELETE CASCADE,
    input JSONB NOT NULL,
    output JSONB,
    status VARCHAR(50) NOT NULL DEFAULT 'pending',
    priority INTEGER DEFAULT 0,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    started_at TIMESTAMP WITH TIME ZONE,
    completed_at TIMESTAMP WITH TIME ZONE,
    error_message TEXT,
    retry_count INTEGER DEFAULT 0,
    max_retries INTEGER DEFAULT 3,
    timeout_seconds INTEGER DEFAULT 300,
    cost DECIMAL(10, 4) DEFAULT 0.0,
    metadata JSONB DEFAULT '{}',
    
    CONSTRAINT tasks_status_check CHECK (status IN ('pending', 'running', 'completed', 'failed', 'cancelled', 'timeout'))
);

CREATE INDEX idx_tasks_agent_id ON tasks(agent_id);
CREATE INDEX idx_tasks_status ON tasks(status);
CREATE INDEX idx_tasks_created_at ON tasks(created_at DESC);
CREATE INDEX idx_tasks_parent_task_id ON tasks(parent_task_id);

-- ============================================
-- AGENT STATES TABLE (for State Manager)
-- ============================================

CREATE TABLE IF NOT EXISTS agent_states (
    agent_id VARCHAR(255) PRIMARY KEY,
    state_data JSONB NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_agent_states_updated_at ON agent_states(updated_at DESC);

-- ============================================
-- CONVERSATIONS TABLE
-- ============================================

CREATE TABLE IF NOT EXISTS conversations (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    task_id UUID REFERENCES tasks(id) ON DELETE CASCADE,
    agent_id UUID REFERENCES agents(id) ON DELETE SET NULL,
    messages JSONB NOT NULL DEFAULT '[]',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    metadata JSONB DEFAULT '{}'
);

CREATE INDEX idx_conversations_task_id ON conversations(task_id);
CREATE INDEX idx_conversations_agent_id ON conversations(agent_id);
CREATE INDEX idx_conversations_created_at ON conversations(created_at DESC);

-- ============================================
-- DOCUMENTS TABLE (RAG)
-- ============================================

CREATE TABLE IF NOT EXISTS documents (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    collection_name VARCHAR(255) NOT NULL,
    filename VARCHAR(255) NOT NULL,
    file_path TEXT,
    file_size BIGINT,
    file_type VARCHAR(50),
    chunk_count INTEGER DEFAULT 0,
    indexed_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    metadata JSONB DEFAULT '{}',
    
    CONSTRAINT documents_collection_filename_unique UNIQUE (collection_name, filename)
);

CREATE INDEX idx_documents_collection_name ON documents(collection_name);
CREATE INDEX idx_documents_indexed_at ON documents(indexed_at DESC);

-- ============================================
-- HUMAN APPROVALS TABLE
-- ============================================

CREATE TABLE IF NOT EXISTS human_approvals (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    task_id UUID REFERENCES tasks(id) ON DELETE CASCADE,
    agent_id UUID REFERENCES agents(id) ON DELETE SET NULL,
    action_type VARCHAR(100) NOT NULL,
    action_details JSONB NOT NULL,
    status VARCHAR(50) NOT NULL DEFAULT 'pending',
    requested_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    responded_at TIMESTAMP WITH TIME ZONE,
    response JSONB,
    timeout_seconds INTEGER DEFAULT 300,
    
    CONSTRAINT approvals_status_check CHECK (status IN ('pending', 'approved', 'rejected', 'timeout'))
);

CREATE INDEX idx_approvals_status ON human_approvals(status);
CREATE INDEX idx_approvals_task_id ON human_approvals(task_id);
CREATE INDEX idx_approvals_requested_at ON human_approvals(requested_at DESC);

-- ============================================
-- METRICS TABLE
-- ============================================

CREATE TABLE IF NOT EXISTS metrics (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    metric_type VARCHAR(100) NOT NULL,
    metric_name VARCHAR(255) NOT NULL,
    metric_value DECIMAL(20, 4) NOT NULL,
    labels JSONB DEFAULT '{}',
    recorded_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_metrics_type_name ON metrics(metric_type, metric_name);
CREATE INDEX idx_metrics_recorded_at ON metrics(recorded_at DESC);

-- ============================================
-- API KEYS TABLE (encrypted)
-- ============================================

CREATE TABLE IF NOT EXISTS api_keys (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    provider VARCHAR(50) NOT NULL,
    key_name VARCHAR(255) NOT NULL,
    encrypted_key TEXT NOT NULL,
    is_active BOOLEAN DEFAULT true,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    last_used_at TIMESTAMP WITH TIME ZONE,
    usage_count INTEGER DEFAULT 0,
    rate_limit_per_minute INTEGER,
    metadata JSONB DEFAULT '{}',
    
    CONSTRAINT api_keys_provider_name_unique UNIQUE (provider, key_name)
);

CREATE INDEX idx_api_keys_provider ON api_keys(provider);
CREATE INDEX idx_api_keys_is_active ON api_keys(is_active);

-- ============================================
-- AUDIT LOG TABLE
-- ============================================

CREATE TABLE IF NOT EXISTS audit_log (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    event_type VARCHAR(100) NOT NULL,
    entity_type VARCHAR(50) NOT NULL,
    entity_id UUID,
    user_id VARCHAR(255),
    action VARCHAR(100) NOT NULL,
    changes JSONB,
    ip_address INET,
    user_agent TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_audit_log_event_type ON audit_log(event_type);
CREATE INDEX idx_audit_log_entity ON audit_log(entity_type, entity_id);
CREATE INDEX idx_audit_log_created_at ON audit_log(created_at DESC);

-- ============================================
-- FUNCTIONS
-- ============================================

-- Update updated_at timestamp automatically
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ language 'plpgsql';

-- Apply to relevant tables
CREATE TRIGGER update_agents_updated_at BEFORE UPDATE ON agents
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_agent_states_updated_at BEFORE UPDATE ON agent_states
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_conversations_updated_at BEFORE UPDATE ON conversations
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

-- ============================================
-- VIEWS
-- ============================================

-- Active agents view
CREATE OR REPLACE VIEW active_agents AS
SELECT 
    id,
    name,
    template_name,
    status,
    created_at,
    last_active_at,
    config
FROM agents
WHERE status IN ('idle', 'busy')
ORDER BY last_active_at DESC;

-- Recent tasks view
CREATE OR REPLACE VIEW recent_tasks AS
SELECT 
    t.id,
    t.status,
    t.created_at,
    t.completed_at,
    t.error_message,
    t.cost,
    a.name as agent_name,
    a.template_name
FROM tasks t
LEFT JOIN agents a ON t.agent_id = a.id
ORDER BY t.created_at DESC
LIMIT 100;

-- Task statistics view
CREATE OR REPLACE VIEW task_statistics AS
SELECT 
    DATE_TRUNC('hour', created_at) as hour,
    status,
    COUNT(*) as count,
    AVG(EXTRACT(EPOCH FROM (completed_at - started_at))) as avg_duration_seconds,
    SUM(cost) as total_cost
FROM tasks
WHERE created_at > NOW() - INTERVAL '24 hours'
GROUP BY DATE_TRUNC('hour', created_at), status
ORDER BY hour DESC;

-- Pending approvals view
CREATE OR REPLACE VIEW pending_approvals AS
SELECT 
    ha.id,
    ha.action_type,
    ha.action_details,
    ha.requested_at,
    ha.timeout_seconds,
    t.id as task_id,
    a.name as agent_name
FROM human_approvals ha
LEFT JOIN tasks t ON ha.task_id = t.id
LEFT JOIN agents a ON ha.agent_id = a.id
WHERE ha.status = 'pending'
ORDER BY ha.requested_at ASC;

-- ============================================
-- SAMPLE DATA (for development/testing)
-- ============================================

-- Insert system agents
INSERT INTO agents (name, template_name, status, config) VALUES
('orchestrator-1', 'orchestrator', 'idle', '{"system": true}'),
('human-proxy-1', 'human_proxy', 'idle', '{"system": true}'),
('agent-generator-1', 'agent_generator', 'idle', '{"system": true}')
ON CONFLICT DO NOTHING;

-- Grant permissions (adjust as needed)
-- GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO agent_user;
-- GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO agent_user;

-- ============================================
-- MAINTENANCE QUERIES
-- ============================================

-- Clean up old completed tasks (older than 30 days)
-- DELETE FROM tasks WHERE status = 'completed' AND completed_at < NOW() - INTERVAL '30 days';

-- Clean up old metrics (older than 7 days)
-- DELETE FROM metrics WHERE recorded_at < NOW() - INTERVAL '7 days';

-- Clean up stopped agents
-- DELETE FROM agents WHERE status = 'stopped' AND updated_at < NOW() - INTERVAL '1 day';

COMMIT;
