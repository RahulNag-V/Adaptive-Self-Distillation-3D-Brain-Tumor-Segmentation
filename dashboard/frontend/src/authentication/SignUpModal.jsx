import React from 'react';
import { SignUp } from '@clerk/react';

export default function SignUpModal() {
  return (
    <SignUp
      routing="virtual"
      appearance={{
        variables: {
          colorPrimary: '#103B5C',
          colorBackground: '#FFFFFF',
          colorText: '#111827',
          colorInputBackground: '#FFFFFF',
          colorInputText: '#111827',
          fontFamily: '"Times New Roman", Times, serif',
          borderRadius: '10px',
        },
        elements: {
          rootBox: 'w-full',
          cardBox: 'w-full shadow-none border-0 rounded-none',
          card: 'shadow-none border-0 rounded-none w-full',
        },
      }}
    />
  );
}
