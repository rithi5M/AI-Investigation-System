import CytoscapeComponent from "react-cytoscapejs";
import { Network } from "lucide-react";

function buildBankElements(records) {
  const nodes = new Map();
  const edges = [];

  records.forEach((record, index) => {
    const account = String(record.account_number || "Unknown");
    const counterparty = String(
      record.counterparty_account || "Unknown"
    );

    const accountId = `account-${account}`;
    const counterpartyId = `account-${counterparty}`;

    if (!nodes.has(accountId)) {
      nodes.set(accountId, {
        data: {
          id: accountId,
          label: `Account\n${account}`,
          kind: "account"
        }
      });
    }

    if (!nodes.has(counterpartyId)) {
      nodes.set(counterpartyId, {
        data: {
          id: counterpartyId,
          label: `Account\n${counterparty}`,
          kind: "account"
        }
      });
    }

    const isDebit = String(record.transaction_type).toUpperCase() === "DEBIT";

    edges.push({
      data: {
        id: `transaction-${index}`,
        source: isDebit ? accountId : counterpartyId,
        target: isDebit ? counterpartyId : accountId,
        label: `${record.transaction_type || "TRANSFER"} ₹${record.amount ?? "0"}`,
        transactionType: record.transaction_type,
        amount: record.amount,
        sourceFile: record.source_file,
        sourceRow: record.source_row
      }
    });
  });

  return [...nodes.values(), ...edges];
}

const bankStylesheet = [
  {
    selector: "node",
    style: {
      label: "data(label)",
      color: "#ffffff",
      "font-size": 12,
      "font-weight": 600,
      "text-valign": "center",
      "text-halign": "center",
      "text-wrap": "wrap",
      "text-max-width": 120,
      width: 120,
      height: 75,
      "background-color": "#315f9e",
      "border-width": 2,
      "border-color": "#8db9f5"
    }
  },
  {
    selector: "edge",
    style: {
      width: 2,
      "line-color": "#7795bd",
      "target-arrow-color": "#7795bd",
      "target-arrow-shape": "triangle",
      "curve-style": "bezier",
      label: "data(label)",
      color: "#b8c8dd",
      "font-size": 9,
      "text-background-color": "#172438",
      "text-background-opacity": 0.9,
      "text-background-padding": 3
    }
  },
  {
    selector: 'edge[transactionType = "DEBIT"]',
    style: {
      "line-color": "#e09a65",
      "target-arrow-color": "#e09a65"
    }
  },
  {
    selector: 'edge[transactionType = "CREDIT"]',
    style: {
      "line-color": "#55c6a5",
      "target-arrow-color": "#55c6a5"
    }
  },
  {
    selector: "node:selected",
    style: {
      "border-width": 4,
      "border-color": "#72e0c4"
    }
  }
];

function BankNetwork({ records = [] }) {
  const validRecords = Array.isArray(records)
    ? records.filter(record => record.account_number)
    : [];

  if (!validRecords.length) {
    return (
      <div className="network-empty">
        <Network size={30} />
        <h3>No bank transactions available</h3>
        <p>Import bank transaction records to view account relationships.</p>
      </div>
    );
  }

  const elements = buildBankElements(validRecords);

  return (
    <div>
      <div className="network-visual">
        <CytoscapeComponent
          elements={elements}
          stylesheet={bankStylesheet}
          layout={{
            name: "cose",
            animate: false,
            nodeRepulsion: 9000,
            idealEdgeLength: 150,
            gravity: 0.3,
            padding: 35
          }}
          style={{
            width: "100%",
            height: "460px"
          }}
        />
      </div>

      <h3 className="subsection-title">
        Bank transaction details
      </h3>

      <div className="record-list">
        {validRecords.map((record, index) => (
          <div className="record-item" key={index}>
            <div className="record-field">
              <span>Account number</span>
              <strong>{record.account_number}</strong>
            </div>

            <div className="record-field">
              <span>Counterparty account</span>
              <strong>{record.counterparty_account || "Unknown"}</strong>
            </div>

            <div className="record-field">
              <span>Transaction type</span>
              <strong>{record.transaction_type || "Unknown"}</strong>
            </div>

            <div className="record-field">
              <span>Amount</span>
              <strong>₹{record.amount ?? "0"}</strong>
            </div>

            <div className="record-field">
              <span>Date and time</span>
              <strong>
                {record.transaction_date || "Unknown"}
                {" "}
                {record.transaction_time || ""}
              </strong>
            </div>

            <div className="record-field">
              <span>Description</span>
              <strong>{record.description || "Not provided"}</strong>
            </div>

            <div className="record-field">
              <span>Source evidence</span>
              <strong>
                {record.source_file || "Unknown"}
                {" · Row "}
                {record.source_row ?? "Unknown"}
              </strong>
            </div>
          </div>
        ))}
      </div>

      <p className="network-disclaimer">
        Arrows represent the recorded transaction direction.
        They do not independently establish the identity of an account
        holder or prove wrongdoing. Verify each transaction against
        its original evidence.
      </p>
    </div>
  );
}

export default BankNetwork;
