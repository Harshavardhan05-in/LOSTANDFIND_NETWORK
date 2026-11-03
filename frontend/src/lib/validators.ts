export function validateEmail(email: string): string | null {
  const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
  if (!email) return 'Email is required';
  if (!emailRegex.test(email)) return 'Invalid email address';
  return null;
}

export function validatePassword(password: string): string | null {
  if (!password) return 'Password is required';
  if (password.length < 8) return 'Password must be at least 8 characters';
  if (!/[A-Z]/.test(password)) return 'Password must contain an uppercase letter';
  if (!/[a-z]/.test(password)) return 'Password must contain a lowercase letter';
  if (!/[0-9]/.test(password)) return 'Password must contain a number';
  if (!/[!@#$%^&*]/.test(password))
    return 'Password must contain a special character (!@#$%^&*)';
  return null;
}

export function validatePhone(phone: string): string | null {
  const phoneRegex = /^[6-9]\d{9}$/;
  if (!phone) return 'Phone number is required';
  if (!phoneRegex.test(phone)) return 'Invalid Indian phone number';
  return null;
}

export function validateRequired(value: string, fieldName: string): string | null {
  if (!value || !value.trim()) return `${fieldName} is required`;
  return null;
}

export function validateMinLength(
  value: string,
  minLength: number,
  fieldName: string
): string | null {
  if (value.length < minLength)
    return `${fieldName} must be at least ${minLength} characters`;
  return null;
}

export function validateMaxLength(
  value: string,
  maxLength: number,
  fieldName: string
): string | null {
  if (value.length > maxLength)
    return `${fieldName} must be at most ${maxLength} characters`;
  return null;
}

export function validateAadhaar(aadhaar: string): string | null {
  const aadhaarRegex = /^\d{12}$/;
  if (!aadhaar) return 'Aadhaar number is required';
  if (!aadhaarRegex.test(aadhaar)) return 'Invalid Aadhaar number (must be 12 digits)';
  return null;
}

export function validatePincode(pincode: string): string | null {
  const pincodeRegex = /^\d{6}$/;
  if (!pincode) return 'Pincode is required';
  if (!pincodeRegex.test(pincode)) return 'Invalid pincode (must be 6 digits)';
  return null;
}

export interface ValidationResult {
  isValid: boolean;
  errors: Record<string, string>;
}

export function validateLoginForm(data: {
  email: string;
  password: string;
}): ValidationResult {
  const errors: Record<string, string> = {};
  const emailError = validateEmail(data.email);
  if (emailError) errors.email = emailError;
  if (!data.password) errors.password = 'Password is required';
  return { isValid: Object.keys(errors).length === 0, errors };
}

export function validateRegisterForm(data: {
  fullName: string;
  email: string;
  phone: string;
  password: string;
  confirmPassword: string;
}): ValidationResult {
  const errors: Record<string, string> = {};

  const nameError = validateRequired(data.fullName, 'Full name');
  if (nameError) errors.fullName = nameError;

  const emailError = validateEmail(data.email);
  if (emailError) errors.email = emailError;

  const phoneError = validatePhone(data.phone);
  if (phoneError) errors.phone = phoneError;

  const passwordError = validatePassword(data.password);
  if (passwordError) errors.password = passwordError;

  if (data.password !== data.confirmPassword)
    errors.confirmPassword = 'Passwords do not match';

  return { isValid: Object.keys(errors).length === 0, errors };
}

export function validateReportForm(data: {
  title: string;
  description: string;
  category: string;
  state: string;
  district: string;
}): ValidationResult {
  const errors: Record<string, string> = {};

  const titleError = validateRequired(data.title, 'Title');
  if (titleError) errors.title = titleError;

  const descError = validateMinLength(data.description, 20, 'Description');
  if (descError) errors.description = descError;

  if (!data.category) errors.category = 'Category is required';
  if (!data.state) errors.state = 'State is required';
  if (!data.district) errors.district = 'District is required';

  return { isValid: Object.keys(errors).length === 0, errors };
}
